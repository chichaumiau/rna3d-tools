import fr.unistra.ibmc.assemble2.gui.Mediator;
import fr.unistra.ibmc.assemble2.io.AssembleProject;
import fr.unistra.ibmc.assemble2.model.Residue;
import fr.unistra.ibmc.assemble2.model.Residue3D;
import fr.unistra.ibmc.assemble2.model.SecondaryStructure;
import fr.unistra.ibmc.assemble2.model.TertiaryStructure;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Comparator;
import java.util.List;

public final class ProjectBatch {
    private static void add(MessageDigest hash, String value) {
        hash.update(value.getBytes(StandardCharsets.UTF_8));
        hash.update((byte) 0);
    }

    public static void main(String[] args) throws Exception {
        File input = new File(args[0]);
        int count = Integer.parseInt(args[1]);
        int size = Integer.parseInt(args[2]);
        int repeats = Integer.parseInt(args[3]);
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        Mediator mediator = new Mediator(null);
        for (int run = 0; run < repeats; run++) {
            AssembleProject project = new AssembleProject(mediator, input);
            project.load(mediator);
            List<SecondaryStructure> structures = project.getSecondaryStructures();
            structures.sort(Comparator.comparing(SecondaryStructure::getId));
            if (structures.size() != count || project.getMolecules().size() != count
                    || project.getTertiaryStructures().size() != count) {
                throw new AssertionError("Wrong structure count");
            }
            for (SecondaryStructure structure : structures) {
                add(hash, structure.getId());
                add(hash, structure.getName());
                add(hash, structure.getMolecule().printSequence());
                List<Residue> residues = structure.getResidues();
                TertiaryStructure model = structure.getLinkedTs();
                if (residues.size() != size || model.getResidues3D().size() != 2) {
                    throw new AssertionError("Wrong residue count");
                }
                for (Residue residue : residues) {
                    add(hash, residue.getAbsolutePosition() + " " + residue.getX() + " " + residue.getY());
                }
                for (Residue3D residue : model.getResidues3D()) {
                    Residue3D.Atom atom = residue.getAtom("P");
                    add(hash, residue.getAbsolutePosition() + " " + atom.getX() + " " + atom.getY() + " " + atom.getZ());
                }
            }
        }
        System.out.printf("Loaded %d projects with %d sequences of %d residues%n", repeats, count, size);
        StringBuilder hexadecimal = new StringBuilder();
        for (byte value : hash.digest()) hexadecimal.append(String.format("%02x", value));
        System.out.println("model digest " + hexadecimal);
    }
}
