package fr.unistra.ibmc.assemble2.io.computations.rnart;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.List;

public final class NuclinMain {
    private static final List<String> REQUIRED = List.of("ATOMS.DAT", "NUCLIN.DAT", "HBND.DAT");
    private static final List<String> OUTPUTS = List.of("NUCLIN.OUT", "LSQ.DAT", "LSQ.INP");

    public static void main(String[] args) {
        if (args.length != 3) {
            System.err.println("Usage: java -jar nuclin.jar DICTIONARIES INPUT_DIRECTORY OUTPUT_DIRECTORY");
            System.exit(2);
        }
        try {
            run(Path.of(args[0]), Path.of(args[1]), Path.of(args[2]));
        } catch (Exception error) {
            System.err.println("NUCLIN: " + error);
            System.exit(1);
        }
    }

    static void run(Path dictionaries, Path input, Path output) throws Exception {
        Path destination = output.toAbsolutePath().normalize();
        if (Files.exists(destination)) throw new IOException("Output already exists: " + destination);
        Path parent = destination.getParent();
        if (!Files.isDirectory(parent)) throw new IOException("Output parent does not exist: " + parent);
        for (String name : REQUIRED) {
            if (!Files.isRegularFile(input.resolve(name))) throw new IOException("Missing " + name);
        }
        Path temporary = Files.createTempDirectory(parent, ".nuclin-");
        try {
            Path scratch = Files.createDirectory(temporary.resolve("scratch"));
            Path completed = Files.createDirectory(temporary.resolve("completed"));
            for (String name : REQUIRED) Files.copy(input.resolve(name), scratch.resolve(name));
            new Nuclin(scratch, dictionaries.toAbsolutePath());
            for (String name : OUTPUTS) {
                Path file = scratch.resolve(name);
                if (!Files.isRegularFile(file) || Files.size(file) == 0) {
                    throw new IOException("Incomplete preprocessor output: " + name);
                }
                Files.move(file, completed.resolve(name));
            }
            Files.move(completed, destination);
        } finally {
            try (var paths = Files.walk(temporary)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(path);
            }
        }
    }
}
