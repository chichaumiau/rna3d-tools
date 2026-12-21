package fr.unistra.ibmc.assemble2.gui;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonNull;
import com.google.gson.JsonObject;
import com.google.gson.JsonPrimitive;
import fr.unistra.ibmc.assemble2.model.Residue;
import fr.unistra.ibmc.assemble2.model.Residue3D;
import fr.unistra.ibmc.assemble2.model.SecondaryStructure;
import fr.unistra.ibmc.assemble2.model.TertiaryStructure;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class ExistingStructureView {
    static final String SCHEMA = "rna3d.selection/v1";
    private static final Pattern LABEL = Pattern.compile("([+-]?[0-9]+)([A-Za-z]?)");
    final String structure;
    final JsonObject dataset;
    private final Map<SecondaryStructure, Map<Integer, JsonObject>> forward = new IdentityHashMap<>();
    private final Map<String, Hit> reverse = new HashMap<>();

    record Hit(SecondaryStructure layout, int position) {}

    ExistingStructureView(String title, Collection<SecondaryStructure> layouts) {
        JsonArray residues = new JsonArray();
        JsonArray atoms = new JsonArray();
        Set<String> seenChains = new HashSet<>();
        List<SecondaryStructure> ordered = new ArrayList<>(layouts);
        ordered.sort(Comparator.comparing(layout -> layout.getMolecule().getId()));
        for (SecondaryStructure layout : ordered) {
            TertiaryStructure coordinates = layout.getLinkedTs();
            if (coordinates == null)
                continue;
            String chain = layout.getMolecule().getName();
            if (!seenChains.add(chain))
                throw new IllegalArgumentException("Linked coordinate sets share the same RNAML molecule name: " + chain);
            Map<Integer, JsonObject> mapping = new HashMap<>();
            forward.put(layout, mapping);
            for (Residue3D coordinate : coordinates.getResidues3D()) {
                int position = coordinate.getAbsolutePosition();
                Matcher label = LABEL.matcher(coordinate.getLabel());
                if (layout.getResidue(position) == null || !label.matches())
                    continue;
                JsonObject identity = new JsonObject();
                identity.addProperty("model", 1);
                identity.addProperty("authChain", chain);
                identity.addProperty("authSequence", label.group(1));
                identity.addProperty("insertion", label.group(2));
                identity.addProperty("component", coordinate.getName());
                identity.add("labelChain", JsonNull.INSTANCE);
                identity.add("labelSequence", JsonNull.INSTANCE);
                identity.add("assemblyOperator", JsonNull.INSTANCE);
                String key = key(identity);
                JsonArray atomIds = new JsonArray();
                for (Residue3D.Atom atom : coordinate.getAtoms()) {
                    if (!atom.hasCoordinatesFilled() || !Float.isFinite(atom.getX()) ||
                            !Float.isFinite(atom.getY()) || !Float.isFinite(atom.getZ()))
                        continue;
                    String id = "rnaml:" + layout.getMolecule().getId() + ":" + position + ":" + atom.getName();
                    JsonObject record = new JsonObject();
                    record.addProperty("id", id);
                    record.addProperty("residueKey", key);
                    record.addProperty("name", atom.getName());
                    record.addProperty("altloc", "");
                    record.addProperty("serial", atoms.size() + 1);
                    String element = atom.getName().replaceFirst("^[0-9]+", "");
                    record.addProperty("element", element.isEmpty() ? "X" : element.substring(0, 1));
                    JsonArray xyz = new JsonArray();
                    xyz.add(new JsonPrimitive(atom.getX()));
                    xyz.add(new JsonPrimitive(atom.getY()));
                    xyz.add(new JsonPrimitive(atom.getZ()));
                    record.add("xyz", xyz);
                    atoms.add(record);
                    atomIds.add(new JsonPrimitive(id));
                }
                if (atomIds.size() == 0)
                    continue;
                if (reverse.put(key, new Hit(layout, position)) != null)
                    throw new IllegalArgumentException("Ambiguous linked residue identity for chain " + chain + ", " + coordinate.getLabel());
                mapping.put(position, identity);
                JsonObject row = new JsonObject();
                for (Map.Entry<String, JsonElement> entry : identity.entrySet())
                    row.add(entry.getKey(), entry.getValue());
                row.add("atomIds", atomIds);
                residues.add(row);
            }
        }
        if (atoms.size() == 0)
            throw new IllegalArgumentException("The project has no linked coordinates with resolvable residue labels.");
        structure = "sha256:" + sha256(atoms.toString());
        dataset = new JsonObject();
        dataset.addProperty("schema", "rna3d.bpviewer/v1");
        dataset.addProperty("title", title);
        dataset.addProperty("structure", structure);
        JsonArray numbers = new JsonArray();
        numbers.add(new JsonPrimitive(1));
        dataset.add("modelOrder", numbers);
        dataset.add("atoms", atoms);
        dataset.add("residues", residues);
        dataset.add("pairs", new JsonArray());
        JsonObject backends = new JsonObject();
        backends.addProperty("rnaview", false);
        backends.addProperty("mcannotate", false);
        dataset.add("backends", backends);
    }

    JsonObject selection(SecondaryStructure layout, List<Residue> selected) {
        JsonArray residues = new JsonArray();
        Map<Integer, JsonObject> mapping = forward.get(layout);
        if (mapping != null) {
            for (Residue residue : selected) {
                JsonObject resolved = mapping.get(residue.getAbsolutePosition());
                if (resolved != null)
                    residues.add(resolved);
            }
        }
        JsonObject message = new JsonObject();
        message.addProperty("schema", SCHEMA);
        message.addProperty("structure", structure);
        message.addProperty("origin", "2d");
        message.add("residues", residues);
        return message;
    }

    List<Hit> hits(JsonObject message) {
        if (!SCHEMA.equals(message.get("schema").getAsString()) ||
                !structure.equals(message.get("structure").getAsString()) ||
                !"3d".equals(message.get("origin").getAsString()))
            return List.of();
        List<Hit> matches = new ArrayList<>();
        for (JsonElement residue : message.getAsJsonArray("residues")) {
            Hit hit = reverse.get(key(residue.getAsJsonObject()));
            if (hit != null)
                matches.add(hit);
        }
        return matches;
    }

    private static String key(JsonObject residue) {
        JsonArray fields = new JsonArray();
        for (String name : List.of("model", "authChain", "authSequence", "insertion", "component", "assemblyOperator"))
            fields.add(residue.get(name));
        return fields.toString();
    }

    static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException error) {
            throw new IllegalStateException(error);
        }
    }
}
