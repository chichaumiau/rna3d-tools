package fr.unistra.ibmc.assemble2.io.computations.rnart;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Comparator;
import java.util.Locale;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        Locale.setDefault(Locale.ROOT);
        if (args.length == 1 && args[0].equals("--help")) {
            usage();
            return;
        }
        if (args.length != 3) {
            usage();
            System.exit(2);
        }
        try {
            int cycles = Integer.parseInt(args[2]);
            if (cycles < 1 || cycles > 30) {
                throw new IllegalArgumentException("cycles must be in 1..30");
            }
            refine(Path.of(args[0]), Path.of(args[1]).toAbsolutePath(), cycles);
        } catch (Exception error) {
            String message = error.getMessage();
            System.err.println("nuclsq: " + (message != null ? message : error.getClass().getSimpleName()));
            System.exit(1);
        }
    }

    private static void usage() {
        System.out.println("Usage: nuclsq INPUT_DIRECTORY NEW_OUTPUT_DIRECTORY CYCLES");
    }

    private static void refine(Path input, Path output, int cycles) throws Exception {
        if (Files.exists(output)) {
            throw new IOException("output directory already exists");
        }
        Path scratch = Files.createTempDirectory(output.getParent(), ".nuclsq-");
        try {
            for (String name : new String[]{"LSQ.DAT", "LSQ.INP"}) {
                Files.copy(input.resolve(name), scratch.resolve(name));
            }
            StringBuilder trace = new StringBuilder("cycle\tweighted_mean_squared_distance_error\toutliers\n");
            for (int cycle = 1; cycle <= cycles; cycle++) {
                NucLSQ solver = new NucLSQ(scratch);
                int outliers = solver.main();
                double residual = solver.weightedMean();
                if (outliers == Integer.MAX_VALUE || !Double.isFinite(residual)) {
                    throw new IOException("invalid or degenerate constraint deck");
                }
                trace.append(cycle).append('\t').append(residual).append('\t').append(outliers).append('\n');
                Files.move(scratch.resolve("LSQ.OUT"), scratch.resolve(String.format("cycle-%02d.OUT", cycle)));
                new IncNuc(scratch + java.io.File.separator);
                if (cycle == cycles) {
                    new MgrNuc(scratch + java.io.File.separator, solver);
                }
            }
            Files.writeString(scratch.resolve("trace.tsv"), trace);
            Files.move(scratch, output, StandardCopyOption.ATOMIC_MOVE);
        } finally {
            if (Files.exists(scratch)) {
                try (var files = Files.walk(scratch)) {
                    for (Path file : files.sorted(Comparator.reverseOrder()).toList()) {
                        Files.delete(file);
                    }
                }
            }
        }
    }
}
