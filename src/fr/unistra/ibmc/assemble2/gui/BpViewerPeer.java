package fr.unistra.ibmc.assemble2.gui;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import javax.swing.SwingUtilities;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

final class BpViewerPeer implements AutoCloseable {
    private final Process process;
    private final BufferedWriter writer;
    private final ExecutorService sending = Executors.newSingleThreadExecutor(task -> {
        Thread thread = new Thread(task, "BPViewer-command");
        thread.setDaemon(true);
        return thread;
    });
    private final Path dataset;
    private final Consumer<JsonObject> receive;
    private final Thread shutdownHook;
    private volatile boolean closed;

    BpViewerPeer(Path program, String bpviewer, JsonObject snapshot, Consumer<JsonObject> receive) throws IOException {
        this.receive = receive;
        dataset = Files.createTempFile("assemble2-bpviewer-", ".json");
        try {
            Files.writeString(dataset, snapshot.toString(), StandardCharsets.UTF_8);
            String node = System.getProperty("assemble2.node", "node");
            process = new ProcessBuilder(node, program.toString(), bpviewer, dataset.toString())
                    .redirectError(ProcessBuilder.Redirect.INHERIT)
                    .start();
        } catch (IOException | RuntimeException error) {
            Files.deleteIfExists(dataset);
            sending.shutdownNow();
            throw error;
        }
        writer = new BufferedWriter(new OutputStreamWriter(process.getOutputStream(), StandardCharsets.UTF_8));
        shutdownHook = new Thread(() -> process.destroy(), "BPViewer-shutdown");
        Runtime.getRuntime().addShutdownHook(shutdownHook);
        Thread reader = new Thread(this::read, "BPViewer-events");
        reader.setDaemon(true);
        reader.start();
    }

    synchronized void send(JsonObject command) {
        if (closed)
            return;
        sending.execute(() -> {
            try {
                writer.write(command.toString());
                writer.newLine();
                writer.flush();
            } catch (IOException error) {
                close();
            }
        });
    }

    boolean isAlive() {
        return !closed && process.isAlive();
    }

    private void read() {
        try (BufferedReader input = new BufferedReader(new InputStreamReader(process.getInputStream(),
                StandardCharsets.UTF_8))) {
            for (String line; (line = input.readLine()) != null;) {
                JsonObject message = new JsonParser().parse(line).getAsJsonObject();
                SwingUtilities.invokeLater(() -> receive.accept(message));
            }
        } catch (IOException | RuntimeException error) {
            if (!closed)
                System.err.println("BPViewer event stream: " + error.getMessage());
        } finally {
            close();
            JsonObject done = new JsonObject();
            done.addProperty("type", "disconnected");
            SwingUtilities.invokeLater(() -> receive.accept(done));
            try {
                Files.deleteIfExists(dataset);
            } catch (IOException error) {
                dataset.toFile().deleteOnExit();
            }
        }
    }

    @Override public synchronized void close() {
        if (closed)
            return;
        closed = true;
        try {
            Runtime.getRuntime().removeShutdownHook(shutdownHook);
        } catch (IllegalStateException ignored) {
            // JVM shutdown already owns the hook.
        }
        sending.shutdownNow();
        process.destroy();
        Thread cleanup = new Thread(() -> {
            try {
                if (!process.waitFor(3, TimeUnit.SECONDS))
                    process.destroyForcibly();
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        }, "BPViewer-cleanup");
        cleanup.setDaemon(true);
        cleanup.start();
    }
}
