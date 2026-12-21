import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import fr.unistra.ibmc.assemble2.Assemble;
import fr.unistra.ibmc.assemble2.gui.Mediator;
import fr.unistra.ibmc.assemble2.gui.SecondaryCanvas;
import fr.unistra.ibmc.assemble2.model.Residue;
import fr.unistra.ibmc.assemble2.model.SecondaryStructure;

import java.awt.event.MouseEvent;
import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.Comparator;
import java.util.List;
import javax.swing.JFrame;
import javax.swing.SwingUtilities;

public final class ViewerReplay {
    private static JsonObject selection(SecondaryCanvas canvas) {
        return (JsonObject) canvas.getClientProperty("bpviewer.selection");
    }

    private static boolean selectedInBrowser(SecondaryCanvas canvas, String chain, String origin) {
        JsonObject message = selection(canvas);
        if (message == null || !origin.equals(message.get("origin").getAsString()))
            return false;
        JsonArray residues = message.getAsJsonArray("residues");
        if (residues.size() != 1 || message.getAsJsonArray("atoms").size() != 1)
            return false;
        JsonObject residue = residues.get(0).getAsJsonObject();
        return chain.equals(residue.get("authChain").getAsString())
                && "7".equals(residue.get("authSequence").getAsString())
                && "A".equals(residue.get("insertion").getAsString());
    }

    private static void sendTestCommand(Mediator mediator, String type, String atom) throws Exception {
        Field field = Mediator.class.getDeclaredField("bpViewer");
        field.setAccessible(true);
        Object peer = field.get(mediator);
        DesktopReplay.require(peer != null, "No BPViewer peer process");
        Method send = peer.getClass().getDeclaredMethod("send", JsonObject.class);
        send.setAccessible(true);
        JsonObject command = new JsonObject();
        command.addProperty("type", type);
        if (atom != null)
            command.addProperty("atom", atom);
        send.invoke(peer, command);
    }

    private static void click(SecondaryCanvas canvas, Residue residue) {
        int x = (int) residue.getCurrentCenterX(canvas.getGraphicContext());
        int y = (int) residue.getCurrentCenterY(canvas.getGraphicContext());
        canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_CLICKED, System.currentTimeMillis(),
                0, x, y, 1, false, MouseEvent.BUTTON1));
    }

    private static void run(File projectLocation) throws Exception {
        Assemble.main(new String[0]);
        DesktopReplay.waitFor(() -> DesktopReplay.anyCanvas() != null, "No live Swing canvas");
        SecondaryCanvas canvas = DesktopReplay.edt(DesktopReplay::anyCanvas);
        Mediator mediator = canvas.getMediator();
        JFrame frame = (JFrame) SwingUtilities.getWindowAncestor(canvas);
        DesktopReplay.edt(() -> {
            mediator.getAssemble().loadData(projectLocation.getAbsolutePath(), "assemble-file");
            return null;
        });
        DesktopReplay.waitFor(() -> canvas.getSecondaryStructure() != null
                && mediator.getTertiaryStructure() != null, "Linked project did not load");
        List<SecondaryStructure> layouts = DesktopReplay.edt(() -> {
            List<SecondaryStructure> structures = mediator.getAssemble().getCurrentAssembleProject()
                    .getSecondaryStructures();
            structures.sort(Comparator.comparing(x -> x.getMolecule().getName()));
            DesktopReplay.choose(frame, "Open linked BPViewer");
            return structures;
        });
        String firstName = layouts.get(0).getMolecule().getName();
        String secondName = layouts.get(1).getMolecule().getName();
        DesktopReplay.waitFor(() -> "Local BPViewer ready".equals(canvas.getClientProperty("bpviewer.status")), "BPViewer failed to connect");
        DesktopReplay.edt(() -> {
            click(canvas, layouts.get(0).getResidue(1));
            return null;
        });
        DesktopReplay.waitFor(() -> selectedInBrowser(canvas, firstName, "2d"), "Forward pair selection failed");

        String atomB = "rnaml:" + layouts.get(1).getMolecule().getId() + ":1:P";
        DesktopReplay.edt(() -> {
            sendTestCommand(mediator, "test-pick", atomB);
            return null;
        });
        DesktopReplay.waitFor(() -> selectedInBrowser(canvas, secondName, "3d")
                && canvas.getSecondaryStructure() == layouts.get(1)
                && canvas.getSelectedResidues().size() == 1
                && canvas.getSelectedResidues().get(0) == layouts.get(1).getResidue(1),
                "Reverse pick resolved the wrong chain or model position");

        DesktopReplay.edt(() -> {
            sendTestCommand(mediator, "close", null);
            return null;
        });
        DesktopReplay.waitFor(() -> {
            Object status = canvas.getClientProperty("bpviewer.status");
            return status != null && status.toString().contains("disconnected");
        }, "Standalone browser disconnect was not reported");

        DesktopReplay.edt(() -> {
            canvas.clearSelection();
            click(canvas, layouts.get(1).getResidue(1));
            DesktopReplay.require(canvas.getSelectedResidues().size() == 1,
                    "Desktop selection stopped after viewer disconnect");
            DesktopReplay.choose(frame, "Open linked BPViewer");
            return null;
        });
        DesktopReplay.waitFor(() -> "Local BPViewer ready".equals(canvas.getClientProperty("bpviewer.status"))
                && selectedInBrowser(canvas, secondName, "2d"), "Viewer reconnect failed");
        DesktopReplay.edt(() -> {
            DesktopReplay.require(layouts.get(0).getLinkedTs().getResidue3DAt(1).getAtom("P").getX() == 1f
                    && layouts.get(1).getLinkedTs().getResidue3DAt(1).getAtom("P").getX() == 11f,
                    "Viewer selection changed a source coordinate");
            mediator.disconnectBpViewer();
            return null;
        });
        System.out.println("Live BPViewer forward/readback, cross-chain reverse pick, disconnect and reopen passed.");
    }

    public static void main(String[] args) {
        try {
            run(new File(args[0]));
            System.exit(0);
        } catch (Throwable error) {
            error.printStackTrace();
            System.exit(1);
        }
    }
}
