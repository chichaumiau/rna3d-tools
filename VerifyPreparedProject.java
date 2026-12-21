import fr.unistra.ibmc.assemble2.Assemble;
import fr.unistra.ibmc.assemble2.gui.Mediator;
import fr.unistra.ibmc.assemble2.gui.SecondaryCanvas;
import fr.unistra.ibmc.assemble2.gui.SecondaryStructureNavigator;
import fr.unistra.ibmc.assemble2.io.AssembleProject;
import fr.unistra.ibmc.assemble2.model.Residue;
import fr.unistra.ibmc.assemble2.model.SecondaryStructure;
import java.awt.Frame;
import java.awt.event.MouseEvent;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import javax.swing.SwingUtilities;

public final class VerifyPreparedProject {
    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    private static void verify(SecondaryStructure structure, Path reference) throws Exception {
        var coordinates = structure.getLinkedTs();
        require(coordinates != null, "Missing linked 3D coordinates");
        Set<String> expectedPairs = new HashSet<>();
        int expectedAtoms = 0;
        for (String row : Files.readAllLines(reference)) {
            String[] fields = row.split("\t");
            switch (fields[0]) {
                case "CHAIN" -> require(structure.getMolecule().getName().equals(fields[1]), "Chain changed");
                case "SEQUENCE" -> require(structure.getMolecule().printSequence().equals(fields[1]), "Sequence changed");
                case "PAIR" -> expectedPairs.add(fields[1] + ":" + fields[2]);
                case "ATOM" -> {
                    var residue = coordinates.getResidue3DAt(Integer.parseInt(fields[1]));
                    require(residue != null && residue.getLabel().equals(fields[2]), "Residue label lost: " + row);
                    var atom = residue.getAtom(fields[3]);
                    require(atom != null && atom.hasCoordinatesFilled(), "Atom lost: " + row);
                    require(atom.getX() == Float.parseFloat(fields[4]) && atom.getY() == Float.parseFloat(fields[5])
                            && atom.getZ() == Float.parseFloat(fields[6]), "Coordinates changed: " + row);
                    expectedAtoms++;
                }
                default -> throw new AssertionError(row);
            }
        }
        Set<String> actualPairs = new HashSet<>();
        for (var pair : structure.getAllBaseBaseInteractions()) {
            require(actualPairs.add(pair.getLocation().getStart() + ":" + pair.getLocation().getEnd()), "Duplicate pair");
        }
        require(expectedPairs.equals(actualPairs), "Base-pair endpoints changed: " + actualPairs);
        long atomCount = 0;
        for (var residue : coordinates.getResidues3D()) {
            atomCount += residue.getAtoms().stream().filter(atom -> atom.hasCoordinatesFilled()).count();
        }
        require(atomCount == expectedAtoms, "Unexpected added atoms");
        System.out.printf("Verified %d residues, %d selected pairs and %d deposited atoms%n",
                          structure.getResidues().size(), actualPairs.size(), atomCount);
    }

    private static SecondaryCanvas visibleCanvas() {
        for (Frame frame : Frame.getFrames()) {
            if (frame.isShowing() && frame instanceof javax.swing.JFrame window) {
                for (var component : window.getContentPane().getComponents()) {
                    SecondaryCanvas canvas = findCanvas(component);
                    if (canvas != null) return canvas;
                }
            }
        }
        return null;
    }

    private static SecondaryCanvas findCanvas(java.awt.Component component) {
        if (component instanceof SecondaryCanvas canvas) return canvas;
        if (component instanceof java.awt.Container container) {
            for (var child : container.getComponents()) {
                SecondaryCanvas canvas = findCanvas(child);
                if (canvas != null) return canvas;
            }
        }
        return null;
    }

    private static void verifyDesktop(Path project, Path reference) throws Exception {
        Assemble.main(new String[0]);
        SecondaryCanvas[] visible = {null};
        for (int attempt = 0; attempt < 100 && visible[0] == null; attempt++) {
            SwingUtilities.invokeAndWait(() -> visible[0] = visibleCanvas());
            if (visible[0] == null) Thread.sleep(75);
        }
        SecondaryCanvas canvas = visible[0];
        require(canvas != null, "No visible canvas");
        SwingUtilities.invokeAndWait(() -> canvas.getMediator().getAssemble().loadData(project.toString(), "assemble-file"));
        for (int attempt = 0; attempt < 100 && canvas.getSecondaryStructure() == null; attempt++) Thread.sleep(75);
        final Exception[] error = {null};
        SwingUtilities.invokeAndWait(() -> {
            try {
                var secondary = canvas.getSecondaryStructure();
                require(secondary != null, "Prepared project did not load");
                verify(secondary, reference);
                Residue residue = secondary.getResidue(4);
                int x = (int) residue.getCurrentCenterX(canvas.getGraphicContext());
                int y = (int) residue.getCurrentCenterY(canvas.getGraphicContext());
                require(x > 0 && y > 0 && x < canvas.getWidth() && y < canvas.getHeight(), "Reference not on the visible canvas");
                canvas.dispatchEvent(new MouseEvent(canvas, MouseEvent.MOUSE_CLICKED, System.currentTimeMillis(),
                        0, x, y, 1, false, MouseEvent.BUTTON1));
                require(canvas.getSelectedResidues().equals(List.of(residue)), "Wrong residue selected");
                require(secondary.getLinkedTs().getResidue3DAt(residue.getAbsolutePosition()).getLabel().equals("4"),
                        "Selection did not map to deposited residue 4");
            } catch (Exception e) {
                error[0] = e;
            }
        });
        if (error[0] != null) throw error[0];
        System.out.println("Live canvas selected source chain 9, residue 4");
    }

    public static void main(String[] args) {
        try {
            Path project = Path.of(args[0]);
            Path reference = Path.of(args[1]);
            if (args.length == 3 && args[2].equals("--desktop")) {
                verifyDesktop(project, reference);
            } else {
                Mediator mediator = new Mediator(null);
                new SecondaryStructureNavigator(mediator);
                AssembleProject reader = new AssembleProject(mediator, project.toFile());
                reader.load(mediator);
                require(reader.getSecondaryStructures().size() == 1, "Expected exactly one imported structure");
                verify(reader.getSecondaryStructures().get(0), reference);
            }
            System.exit(0);
        } catch (Throwable failure) {
            failure.printStackTrace();
            System.exit(1);
        }
    }
}
