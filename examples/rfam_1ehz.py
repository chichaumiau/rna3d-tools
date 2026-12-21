"""Prepare and verify the public Rfam RF00005 to 1EHZ reference mapping."""

import argparse
from collections import Counter
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re

from Bio import AlignIO, SeqIO
from Bio.PDB.MMCIF2Dict import MMCIF2Dict

from rna3d_s2s import AmbiguousMapping, MappingIndex, canonical, map_report


def extract_family(path):
    with gzip.open(path, "rb") as archive:
        block = []
        for line in archive:
            block.append(line)
            if line.strip() != b"//":
                continue
            if any(re.match(rb"^#=GF\s+AC\s+RF00005\s*$", part) for part in block):
                return b"".join(block).lstrip()
            block = []
    raise ValueError("Rfam release archive did not contain RF00005")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed_archive", type=Path)
    parser.add_argument("structure", type=Path)
    parser.add_argument("seed_accession", type=Path)
    parser.add_argument("deposit_accession", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    seed = extract_family(args.seed_archive)
    target = "K01553.1/1-73"
    rows = AlignIO.read(StringIO(seed.decode("utf-8")), "stockholm")
    observed = [str(row.seq).replace("-", "").replace(".", "") for row in rows if row.id == target]
    assert len(observed) == 1, "Expected one Rfam seed row for the yeast tRNA accession"
    a, b = (SeqIO.read(p, "genbank") for p in (args.seed_accession, args.deposit_accession))
    assert (a.id, b.id) == ("K01553.1", "M10263.1")
    assert all(record.annotations.get("organism") == "Saccharomyces cerevisiae" for record in (a, b))
    doc = MMCIF2Dict(str(args.structure))
    assert doc["_entry.id"] == ["1EHZ"] and doc["_struct_ref.pdbx_db_accession"] == ["M10263"]
    assert doc["_struct_ref_seq.pdbx_strand_id"] == ["A"]
    assert doc["_struct_ref_seq.seq_align_beg"] == doc["_struct_ref_seq.db_align_beg"] == ["1"]
    assert doc["_struct_ref_seq.seq_align_end"] == doc["_struct_ref_seq.db_align_end"] == ["76"]
    chain = canonical("".join(doc["_entity_poly.pdbx_seq_one_letter_code_can"][0].split()))
    assert len(chain) == 76 and canonical(str(a.seq)) == canonical(str(b.seq)) == chain
    assert canonical(observed[0]) == chain[:73]

    args.output.mkdir()
    alignment = args.output / "RF00005.seed"
    alignment.write_bytes(seed)
    try:
        map_report(alignment, args.structure, "stockholm", target, "A")
    except AmbiguousMapping as exc:
        (args.output / "ambiguity.json").write_text(json.dumps(
            {"earliest": exc.first, "latest": exc.last}, indent=2) + "\n")
    else:
        raise AssertionError("Expected alternate embeddings in the repeated terminal sequence")

    explicit = {
        "source": "K01553.1 and 1EHZ-linked M10263.1, identical full 76-position yeast tRNA records",
        "source_accession_sha256": {record.id: sha256(p.read_bytes()).hexdigest()
                                    for record, p in ((a, args.seed_accession), (b, args.deposit_accession))},
        "pairs": [{"target_index": i, "label_seq_id": i} for i in range(1, 74)],
    }
    (args.output / "pairs.json").write_text(json.dumps(explicit, indent=2) + "\n")
    report = map_report(alignment, args.structure, "stockholm", target, "A", explicit=explicit)
    index = MappingIndex(report)
    for row in report["columns"]:
        if row["status"] != "observed":
            continue
        r = row["residue"]
        found = index.reverse(r["model"], r["auth_chain"], r["auth_seq_id"], r["insertion"])
        assert row["column"] == found and index.column(found) == row
        assert r["label_seq_id"] == row["target_index"] == int(r["auth_seq_id"])
    counts = Counter(row["status"] for row in report["columns"])
    assert counts["observed"] == 73
    (args.output / "map.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(dict(counts=counts, alignment_sha256=report["alignment_sha256"],
                          structure_sha256=report["structure_sha256"],
                          explicit_mapping_sha256=report["explicit_mapping_sha256"])))


if __name__ == "__main__":
    main()
