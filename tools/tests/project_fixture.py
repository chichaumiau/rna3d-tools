"""Generate display-only RNAML projects for the legacy loader."""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

def write(path, element):
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(element).write(path, xml_declaration=True, encoding="utf-8")

def generate(root, count, size, desktop=False, alignment=False):
    for i in range(count):
        key = f"{i+1:024x}"
        model_key = f"{i+count+1:024x}"
        three_d_key = f"{i+count*2+1:024x}"
        tag = f"Display {i+1:03d}"
        doc = ET.Element("rnaml")
        molecule = ET.SubElement(doc, "molecule", type="rna")
        identity = ET.SubElement(molecule, "identity")
        ET.SubElement(identity, "name").text = tag
        sequence = ET.SubElement(molecule, "sequence", length=str(size))
        ET.SubElement(sequence, "seq-data").text = ("ACGU" * size)[:size]
        write(root / "Molecules" / (key + ".rnaml"), doc)

        doc = ET.Element("rnaml")
        annotation = ET.SubElement(doc, "structure-annotation", {
            "name": tag, "molecule-ids": key + ".rnaml",
            "tertiary-structure-id": three_d_key + ".rnaml",
        })
        if desktop:
            ET.SubElement(annotation, "helix", {
                "name": "H1", "base5-id": "1", "base3-id": str(size), "length": "3",
            })
            ET.SubElement(annotation, "single-strand", {
                "name": "loop", "base5-id": "4", "base3-id": str(size - 3),
            })
        display = ET.SubElement(annotation, "secondary-structure-display")
        for position in range(1, size + 1):
            ET.SubElement(display, "ss-base-coord", {
                "base-id": str(position), "x": str(50 + ((position - 1) % 50) * 24),
                "y": str(65 + ((position - 1) // 50) * 25),
            })
        write(root / "SecondaryStructures" / (model_key + ".rnaml"), doc)

        doc = ET.Element("rnaml")
        structure = ET.SubElement(doc, "tertiary-structure", {
            "molecule-ids": key + ".rnaml",
        })
        for position in (1, size):
            base = ET.SubElement(structure, "base", {
                "base-id": "7A" if desktop and position == 1 else str(position),
                "position": str(position),
            })
            ET.SubElement(base, "atom", {
                "type": "P", "x": str(position + i * 10), "y": "0.25", "z": "-0.50",
            })
        write(root / "TertiaryStructures" / (three_d_key + ".rnaml"), doc)

    session = ET.Element("session")
    ET.SubElement(session, "user-selections")
    write(root / ".session.xml", session)
    if alignment:
        doc = ET.Element("rnaml")
        view = ET.SubElement(doc, "alignment", {
            "name": "Reference view",
            "structure-annotation-id": f"{count+1:024x}.rnaml",
        })
        ET.SubElement(view, "consensus2D").text = "." * size
        reference = ET.SubElement(view, "ali-sequence", {
            "molecule-id": "000000000000000000000001.rnaml", "position": "0",
        })
        ET.SubElement(reference, "structural-identity", start="1", end=str(size))
        write(root / "StructuralAlignments" / (f"{3*count+1:024x}.rnaml"), doc)

if __name__ == "__main__":
    flags = set(sys.argv[4:])
    generate(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]),
             desktop="--desktop" in flags, alignment="--alignment" in flags)
