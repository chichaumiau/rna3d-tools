"""Write a directional deformation profile with stable residue identifiers."""

import argparse
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from Bio.PDB.PDBExceptions import PDBConstructionException
import numpy as np

from .coordinates import coordinate_pairs
from .profile import rows


def _mean(values):
    available = [v for v in values if v is not None]
    return sum(available) / len(available) if available else None


def _file_digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for piece in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(piece)
    return digest.hexdigest()


def write_profile(stream, pairs, metadata, *, full):
    """Emit the matrix one row at a time and accumulate finite summaries."""
    n = len(pairs)
    column_sums = [0.0] * n
    column_counts = [0] * n
    row_means, diagonals, local_rmsds = [], [], []
    stream.write('{"matrix":[' if full else '{"matrix":null')
    for anchor, (row, rmsd) in enumerate(rows(pairs)):
        if full:
            if anchor:
                stream.write(",\n")
            json.dump(row, stream, allow_nan=False)
        row_means.append(_mean(row))
        diagonals.append(row[anchor])
        local_rmsds.append(rmsd)
        for site, value in enumerate(row):
            if value is not None:
                column_sums[site] += value
                column_counts[site] += 1
    if full:
        stream.write("]")
    summary = {
        "units": "angstrom",
        "row_mean": row_means,
        "column_mean": [s / c if c else None for s, c in zip(column_sums, column_counts)],
        "diagonal_mean_displacement": diagonals,
        "anchor_rmsd": local_rmsds,
        "valid_anchor": [r is not None for r in local_rmsds],
        "atom_count": [len(pair.model) for pair in pairs],
        **metadata,
    }
    stream.write("," + json.dumps(summary, allow_nan=False)[1:] + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("model", type=Path)
    parser.add_argument("--mapping", type=Path, help="JSON pairs of model and reference residue IDs")
    parser.add_argument("--reference-model", type=int, help="One-based model position")
    parser.add_argument("--model-model", type=int, help="One-based model position")
    parser.add_argument("--evaluation", action="store_true", help="Use installed Evaluation correspondence")
    parser.add_argument("--summary", action="store_true", help="Skip writing the matrix")
    parser.add_argument("--output", "-o", type=Path, help="Write atomically to a file")
    options = parser.parse_args(argv)
    temporary = None
    try:
        mapping = json.loads(options.mapping.read_text()) if options.mapping else None
        source_paths = [options.model, options.reference]
        if options.mapping:
            source_paths.append(options.mapping)
        if options.output and any(options.output.resolve() == p.resolve() for p in source_paths):
            raise ValueError("Output cannot replace an input")
        digests = {name: _file_digest(path) for name, path in
                   [("model_sha256", options.model), ("reference_sha256", options.reference)]}
        pairs, identities = coordinate_pairs(
            options.model, options.reference, model_ordinal=options.model_model,
            reference_ordinal=options.reference_model, mapping=mapping, evaluation=options.evaluation,
        )
        if any(_file_digest(path) != digests[name] for name, path in
               [("model_sha256", options.model), ("reference_sha256", options.reference)]):
            raise ValueError("An input changed while reading it")
        if options.output:
            out = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                              dir=options.output.parent, prefix=".dp-")
            temporary = Path(out.name)
        else:
            out = nullcontext(sys.stdout)
        with out as stream:
            write_profile(stream, pairs, {
                "schema": 1, "residues": identities,
                "model_ordinal": options.model_model or 1,
                "reference_ordinal": options.reference_model or 1,
                "correspondence": "evaluation" if options.evaluation else
                                  ("explicit" if mapping is not None else "exact_identity"),
                **digests,
            }, full=not options.summary)
        if temporary:
            temporary.replace(options.output)
            temporary = None
    except (OSError, ValueError, KeyError, TypeError, IndexError, PDBConstructionException,
            np.linalg.LinAlgError) as exc:
        print(f"rna-deformation-profile: {exc}", file=sys.stderr)
        return 1
    finally:
        if temporary and temporary.exists():
            temporary.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
