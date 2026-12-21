import io.github.fjossinet.rnartist.RNArtist;
import io.github.fjossinet.rnartist.core.model.RNArtistDB;
import io.github.fjossinet.rnartist.gui.TaskDialog;
import io.github.fjossinet.rnartist.io.LoadStructure;
import io.github.fjossinet.rnartist.model.RNArtistDrawing;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import javafx.animation.AnimationTimer;
import javafx.application.Application;
import javafx.application.Platform;
import javafx.scene.Node;
import javafx.scene.Parent;
import javafx.scene.control.Button;
import javafx.scene.control.ButtonType;
import javafx.scene.control.DialogPane;
import javafx.stage.Stage;
import javafx.stage.Window;

/** Drive the actual desktop window and its action handlers using the JavaFX event queue. */
public final class DesktopReplay extends Application {
    private static final long START = System.nanoTime();
    private static final long TIMEOUT_SECONDS = 40;

    private static void require(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }

    private static <T> T onFx(Callable<T> callback) throws Exception {
        FutureTask<T> task = new FutureTask<>(callback);
        Platform.runLater(task);
        return task.get(TIMEOUT_SECONDS, TimeUnit.SECONDS);
    }

    private static void awaitFx(Callable<Boolean> condition, String detail) throws Exception {
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(TIMEOUT_SECONDS);
        do {
            if (onFx(condition)) return;
            Thread.sleep(25);
        } while (System.nanoTime() < deadline);
        throw new AssertionError(detail);
    }

    private static Button toolbarButton(Stage stage, String tooltip) {
        ArrayDeque<Node> nodes = new ArrayDeque<>();
        nodes.add(stage.getScene().getRoot());
        while (!nodes.isEmpty()) {
            Node node = nodes.removeFirst();
            if (node instanceof Button button && button.getTooltip() != null
                    && tooltip.equals(button.getTooltip().getText())) return button;
            if (node instanceof Parent parent) nodes.addAll(parent.getChildrenUnmodifiable());
        }
        throw new AssertionError("Missing control: " + tooltip);
    }

    private static void fire(Stage stage, String tooltip) throws Exception {
        onFx(() -> {
            Button button = toolbarButton(stage, tooltip);
            require(!button.isDisabled(), "Disabled control: " + tooltip);
            button.fire();
            return null;
        });
    }

    private static RNArtistDrawing load(RNArtist app, Path script) throws Exception {
        RNArtistDrawing before = onFx(() -> app.getMediator().getCurrentDrawing().get());
        onFx(() -> {
            TaskDialog dialog = new TaskDialog(app.getMediator());
            dialog.setTask(new LoadStructure(app.getMediator(), script.toString()));
            return null;
        });
        awaitFx(() -> {
            RNArtistDrawing loaded = app.getMediator().getCurrentDrawing().get();
            return loaded != null && loaded != before
                && loaded.getDslScriptInvariantSeparatorsPath().equals(script.toString());
        }, "Open or reopen did not set the drawing");
        awaitFx(() -> Window.getWindows().stream().filter(Window::isShowing).count() == 1,
            "Open dialog did not close");
        return onFx(() -> app.getMediator().getCurrentDrawing().get());
    }

    private static boolean confirmSave(Stage main) {
        for (Window window : new ArrayList<>(Window.getWindows())) {
            if (window == main || !window.isShowing() || window.getScene() == null) continue;
            if (window.getScene().getRoot() instanceof DialogPane pane
                    && pane.lookupButton(ButtonType.OK) instanceof Button ok) {
                ok.fire();
                return true;
            }
        }
        return false;
    }

    private static boolean svgReady(Path path) {
        try {
            return Files.isRegularFile(path) && Files.readString(path).stripTrailing().endsWith("</svg>");
        } catch (IOException ex) {
            return false;
        }
    }

    private static void exercise(RNArtist app, Stage main, Path work) throws Exception {
        Path script = work.resolve("input").resolve("drawing.kts");
        Path svg = work.resolve("plots").resolve("drawing.svg");
        onFx(() -> {
            app.getCurrentDB().set(new RNArtistDB(work.toString()));
            app.getCurrentDBFolderAbsPath().set(script.getParent().toString());
            return null;
        });
        RNArtistDrawing drawing = load(app, script);
        require(onFx(() -> drawing.getSecondaryStructureDrawing().getResidues().size()) == 12,
            "Loaded drawing lost residues");
        boolean before = onFx(() -> drawing.getSecondaryStructureDrawing().getResidues().get(0).isFullDetails());
        fire(main, "Use details level 5 for the full 2D");
        require(onFx(() -> drawing.getSecondaryStructureDrawing().getResidues().get(0).isFullDetails()),
            "Theme button did not show residue details");
        fire(main, "Go to former step in theme history");
        require(onFx(() -> drawing.getSecondaryStructureDrawing().getResidues().get(0).isFullDetails()) == before,
            "Undo did not restore the previous theme");
        fire(main, "Go to next step in theme history");
        require(onFx(() -> drawing.getSecondaryStructureDrawing().getResidues().get(0).isFullDetails()),
            "Redo did not restore residue details");
        Platform.runLater(() -> toolbarButton(main, "Save/update 2D in current DB folder").fire());
        awaitFx(() -> confirmSave(main), "Save confirmation was not available");
        awaitFx(() -> svgReady(svg) && Window.getWindows().stream().filter(Window::isShowing).count() == 1,
            "Save did not complete its configured SVG export");
        String exported = Files.readString(svg);
        require(exported.startsWith("<svg") && exported.contains("<circle") && !exported.contains("NaN"),
            "The exported SVG lost geometry");
        RNArtistDrawing reopened = load(app, script);
        require(onFx(() -> reopened.getSecondaryStructureDrawing().getResidues().size()) == 12,
            "Reopening changed residue count");
        require(onFx(() -> reopened.getSecondaryStructureDrawing().getResidues().get(0).isFullDetails()),
            "Reopening lost the saved theme change");
        System.out.println("Desktop load edit undo redo save reopen and SVG verified");
    }

    @Override public void start(Stage primary) {
        RNArtist app = new RNArtist();
        app.start(primary);
        new AnimationTimer() {
            @Override public void handle(long now) {
                if (!primary.isShowing()) return;
                stop();
                require(primary.getScene() != null && Objects.equals(primary.getTitle(), "RNArtist"),
                    "Primary window did not render a scene");
                System.err.printf(Locale.ROOT, "visible_seconds=%.9f%n", (System.nanoTime() - START) / 1.0e9);
                System.out.println("RNArtist primary stage and first pulse verified");
                if (getParameters().getRaw().isEmpty()) System.exit(0);
                Thread replay = new Thread(() -> {
                    try {
                        exercise(app, primary, Path.of(getParameters().getRaw().getFirst()).toAbsolutePath());
                        System.exit(0);
                    } catch (Throwable error) {
                        error.printStackTrace();
                        System.exit(1);
                    }
                });
                replay.setName("desktop-replay");
                replay.start();
            }
        }.start();
    }

    public static void main(String[] args) {
        launch(args);
    }
}
