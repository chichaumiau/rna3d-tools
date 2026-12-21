import fr.unistra.ibmc.assemble2.Assemble;
import fr.unistra.ibmc.assemble2.gui.Mediator;
import fr.unistra.ibmc.assemble2.gui.SecondaryCanvas;
import fr.unistra.ibmc.assemble2.io.AssembleProject;
import fr.unistra.ibmc.assemble2.model.Residue;
import fr.unistra.ibmc.assemble2.model.Residue3D;
import java.awt.Component;
import java.awt.Container;
import java.awt.Window;
import java.awt.event.ActionEvent;
import java.awt.event.InputEvent;
import java.awt.event.MouseEvent;
import java.awt.geom.Point2D;
import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.FutureTask;
import java.util.concurrent.Callable;
import java.util.stream.Collectors;
import javax.swing.JFrame;
import javax.swing.JMenu;
import javax.swing.JMenuBar;
import javax.swing.JMenuItem;
import javax.swing.SwingUtilities;

public final class DesktopReplay {
    static <T> T edt(Callable<T> work) throws Exception {
        FutureTask<T> action = new FutureTask<>(work);
        SwingUtilities.invokeAndWait(action);
        return action.get();
    }

    private static SecondaryCanvas findCanvas(Component component) {
        if (component instanceof SecondaryCanvas) return (SecondaryCanvas) component;
        if (component instanceof Container) {
            for (Component child : ((Container) component).getComponents()) {
                SecondaryCanvas canvas = findCanvas(child);
                if (canvas != null) return canvas;
            }
        }
        return null;
    }

    static SecondaryCanvas anyCanvas() {
        for (Window window : Window.getWindows()) {
            if (!window.isShowing()) continue;
            SecondaryCanvas canvas = findCanvas(window);
            if (canvas != null && canvas.isShowing()) return canvas;
        }
        return null;
    }

    static void require(boolean test, String detail) {
        if (!test) throw new AssertionError(detail);
    }

    static void waitFor(Callable<Boolean> test, String detail) throws Exception {
        long cutoff = System.nanoTime() + 12_000_000_000L;
        while (!edt(test) && System.nanoTime() < cutoff) Thread.sleep(30);
        require(edt(test), detail);
    }

    static void choose(JFrame frame, String label) {
        JMenuBar bar = frame.getJMenuBar();
        for (int i = 0; i < bar.getMenuCount(); i++) {
            JMenu menu = bar.getMenu(i);
            if (menu == null) continue;
            for (int j = 0; j < menu.getItemCount(); j++) {
                JMenuItem item = menu.getItem(j);
                if (item != null && item.getText().equals(label)) {
                    require(item.isEnabled(), "Disabled menu item: " + label);
                    item.doClick();
                    return;
                }
            }
        }
        throw new AssertionError("Missing menu item: " + label);
    }

    private static List<Point2D> layout(SecondaryCanvas canvas) {
        return canvas.getSecondaryStructure().getResidues().stream()
                .map(Residue::getRealCoordinates).collect(Collectors.toList());
    }

    private static void dragHelix(SecondaryCanvas canvas, int x, int y) {
        long when = System.currentTimeMillis();
        int drag = InputEvent.ALT_DOWN_MASK | InputEvent.BUTTON3_DOWN_MASK;
        canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_PRESSED, when, drag,
                x, y, 1, false, MouseEvent.BUTTON3));
        canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_DRAGGED, when, drag,
                x + 20, y + 20, 0, false, MouseEvent.NOBUTTON));
        canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_RELEASED, when, InputEvent.ALT_DOWN_MASK,
                x + 20, y + 20, 1, false, MouseEvent.BUTTON3));
    }

    private static void run(File project) throws Exception {
        Assemble.main(new String[0]);
        waitFor(() -> anyCanvas() != null, "No live project canvas");
        SecondaryCanvas canvas = edt(DesktopReplay::anyCanvas);
        Mediator mediator = canvas.getMediator();
        JFrame frame = (JFrame) SwingUtilities.getWindowAncestor(canvas);
        edt(() -> {
            mediator.getAssemble().loadData(project.getAbsolutePath(), "assemble-file");
            return null;
        });
        waitFor(() -> canvas.getSecondaryStructure() != null
                && mediator.getTertiaryStructure() != null, "Project did not finish loading");
        edt(() -> {
            require(frame.isShowing(), "Frame closed after load");
            require(canvas.getSecondaryStructure().getMolecule().getName().equals("Display 001"), "Wrong project");
            require(mediator.getTertiaryStructure().getResidue3DAt(1).getAtom("P").getX() == 1f, "Wrong atom");
            require(mediator.getTertiaryStructure().getResidue3DAt(1).getLabel().equals("7A"),
                    "The source residue label was lost during import");
            require(mediator.getTertiaryStructure().getResidue3DAt(2) == null, "Missing atom fabricated");
            Residue residue = canvas.getSecondaryStructure().getResidue(1);
            int x = (int) residue.getCurrentCenterX(canvas.getGraphicContext());
            int y = (int) residue.getCurrentCenterY(canvas.getGraphicContext());
            require(x > 0 && y > 0 && x < canvas.getWidth() && y < canvas.getHeight(), "Residue not visible");
            canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_CLICKED, System.currentTimeMillis(),
                    0, x, y, 1, false, MouseEvent.BUTTON1));
            require(canvas.getSelectedResidues().size() == 1 && canvas.getSelectedResidues().get(0) == residue,
                    "Live canvas selected the wrong residue");
            canvas.selectHelix(canvas.getSecondaryStructure().getHelices().get(0));
            List<Point2D> original = layout(canvas);
            dragHelix(canvas, x, y);
            require(!layout(canvas).equals(original), "Canvas drag did not change the layout");
            canvas.getActionMap().get("undo-layout").actionPerformed(
                    new ActionEvent(canvas, ActionEvent.ACTION_PERFORMED, "undo-layout"));
            require(layout(canvas).equals(original), "Undo did not restore the exact layout");
            residue.setRealCoordinates(57, 68);
            canvas.repaint();
            choose(frame, "Save Project");
            return null;
        });
        Path saved = project.toPath().resolve("SecondaryStructures/000000000000000000000002.rnaml");
        waitFor(() -> Files.readString(saved).contains("x=\"57.0\""), "Save did not finish");
        // The project reader updates the navigator for records from real desktop sessions.
        edt(() -> {
            AssembleProject reopen = new AssembleProject(mediator, project);
            reopen.load(mediator);
            Residue residue = reopen.getSecondaryStructures().get(0).getResidue(1);
            require(residue.getX() == 57 && residue.getY() == 68, "2D edit was not saved");
            Residue3D old = reopen.getTertiaryStructures().get(0).getResidue3DAt(1);
            require(old.getAtom("P").getX() == 1.0f, "2D edit changed original 3D coordinates");
            require(old.getLabel().equals("7A"), "The source residue label was lost after save and reopen");
            return null;
        });
        System.out.println("Live Assemble2 desktop load, click, drag, undo, save, and reopen passed.");
    }

    public static void main(String[] args) {
        try {
            run(Path.of(args[0]).toFile());
            System.exit(0);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
    }
}
