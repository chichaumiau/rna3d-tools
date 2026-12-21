package fr.unistra.ibmc.assemble2.io.computations.rnart;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Comparator;
import java.util.HexFormat;
import java.util.List;

public final class Batch {
    public static void main(String[] args) throws Exception {
        Path dictionaries = Path.of(args[0]);
        Path deck = Path.of(args[1]);
        int repetitions = Integer.parseInt(args[2]);
        Path scratch = Files.createTempDirectory("nuclin-benchmark-");
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try {
            for (int i = 0; i < repetitions; i++) {
                Path output = scratch.resolve("deck-" + i);
                NuclinMain.run(dictionaries, deck, output);
                for (String name : List.of("LSQ.DAT", "LSQ.INP", "NUCLIN.OUT")) {
                    Path file = output.resolve(name);
                    digest.update(Files.readAllBytes(file));
                    Files.delete(file);
                }
                Files.delete(output);
            }
            System.out.println("sha256 " + HexFormat.of().formatHex(digest.digest())
                               + " for " + repetitions + " deck conversions");
        } finally {
            try (var paths = Files.walk(scratch)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(path);
            }
        }
    }
}
