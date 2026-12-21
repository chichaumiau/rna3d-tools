import fr.unistra.ibmc.assemble2.Assemble;
import fr.unistra.ibmc.assemble2.gui.Mediator;
import fr.unistra.ibmc.assemble2.gui.SecondaryCanvas;
import fr.unistra.ibmc.assemble2.model.Residue;
import java.awt.event.MouseEvent;
import java.io.File;

public final class DesktopLoadBench {
    private static void run(File project, int repetitions) throws Exception {
        Assemble.main(new String[0]);
        DesktopReplay.waitFor(() -> DesktopReplay.anyCanvas() != null, "No live main canvas");
        SecondaryCanvas canvas = DesktopReplay.edt(DesktopReplay::anyCanvas);
        Mediator mediator = canvas.getMediator();
        for (int i = 0; i < repetitions; i++) {
            DesktopReplay.edt(() -> {
                mediator.clearSession();
                mediator.getAssemble().loadData(project.getAbsolutePath(), "assemble-file");
                return null;
            });
            DesktopReplay.waitFor(() -> mediator.getTertiaryStructure() != null
                            && canvas.getSecondaryStructure() != null,
                    "Failed to display the saved project");
            DesktopReplay.edt(() -> {
                canvas.paintImmediately(canvas.getVisibleRect());
                Residue residue = canvas.getSecondaryStructure().getResidue(1);
                int x = (int) residue.getCurrentCenterX(canvas.getGraphicContext());
                int y = (int) residue.getCurrentCenterY(canvas.getGraphicContext());
                canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_CLICKED, System.currentTimeMillis(),
                        0, x, y, 1, false, MouseEvent.BUTTON1));
                DesktopReplay.require("Display 001".equals(canvas.getSecondaryStructure().getMolecule().getName())
                                && canvas.getSelectedResidues().size() == 1
                                && canvas.getSelectedResidues().get(0) == residue,
                        "Incorrect live selection in the reference layout");
                DesktopReplay.require(mediator.getTertiaryStructure().getResidue3DAt(1).getAtom("P").getX() == 1f,
                        "Incorrect model coordinates");
                return null;
            });
        }
        System.out.println("Started Swing, opened the saved project, painted, and selected its reference residue "
                + repetitions + " times.");
    }

    public static void main(String[] args) {
        try {
            run(new File(args[0]), Integer.parseInt(args[1]));
            System.exit(0);
        } catch (Throwable error) {
            error.printStackTrace();
            System.exit(1);
        }
    }
}
