"""Read fixed coordinates and preserve the residue and conformer identities."""

from dataclasses import dataclass
from pathlib import Path

from Bio import PDB

from .profile import AtomPairs


@dataclass(frozen=True)
class Residue:
    key: tuple
    name: str
    atoms: dict
    conformer: str


def _atom_name(name):
    name = name.strip().replace("*", "'")
    return {"O1P": "OP1", "O2P": "OP2"}.get(name, name)


def _read(path, ordinal):
    suffix = path.suffix.lower()
    if suffix in (".pdb", ".ent"):
        parser = PDB.PDBParser(PERMISSIVE=False, QUIET=True)
    elif suffix in (".cif", ".mmcif"):
        parser = PDB.MMCIFParser(QUIET=True)
    else:
        raise ValueError(f"Unsupported coordinate extension {suffix!r}")
    models = list(parser.get_structure("input", path))
    if ordinal is None and len(models) != 1:
        raise ValueError("Select a model ordinal for a multi-model structure")
    index = 0 if ordinal is None else ordinal - 1
    if not 0 <= index < len(models):
        raise ValueError("Model ordinal out of range")
    choices = {}
    for chain in models[index]:
        for residue in chain:
            hetero, number, insertion = residue.id
            name = residue.resname.strip()
            if hetero != " " and name not in {"A", "C", "G", "U", "T", "1MA", "PSU"}:
                continue
            if residue.is_disordered() == 2:
                raise ValueError("Select an alternate residue identity before comparing")
            key = chain.id.strip(), number, insertion.strip()
            if key in choices:
                raise ValueError(f"Duplicate residue identity {key!r}")
            atoms = {}
            weights = {}
            for atom in residue.get_unpacked_list():
                if atom.element in {"H", "D"}:
                    continue
                label = atom.altloc.strip()
                identifier = label, _atom_name(atom.name)
                if identifier in atoms:
                    raise ValueError(f"Duplicate atom identity at {key!r}: {identifier!r}")
                atoms[identifier] = atom.coord
                if label:
                    weights[label] = weights.get(label, 0.0) + (atom.occupancy or 0.0)
            selected = min(weights, key=lambda label: (-weights[label], label), default="")
            shared = {atom: xyz for (label, atom), xyz in atoms.items() if not label}
            shared.update({atom: xyz for (label, atom), xyz in atoms.items() if label == selected})
            choices[key] = Residue(key, name, shared, selected)
    return choices


def _match_local(model, reference, model_ordinal, reference_ordinal, explicit):
    left = _read(model, model_ordinal)
    right = _read(reference, reference_ordinal)
    if explicit is None:
        if left.keys() != right.keys() or any(left[k].name != r.name for k, r in right.items()):
            raise ValueError("Residue identities differ. Supply an explicit correspondence.")
        keys = [(key, key) for key in right]
    else:
        keys = [(tuple(row["model"]), tuple(row["reference"])) for row in explicit["pairs"]]
        if (len({a for a, _ in keys}) != len(keys) or len({b for _, b in keys}) != len(keys)):
            raise ValueError("Residue correspondence must be one-to-one")
    return [(left[a], right[b]) for a, b in keys]


def _match_evaluation(model, reference, model_ordinal, reference_ordinal, explicit):
    try:
        from rnapuzzles.evaluation.coordinates import correspondence, read_structure
    except ImportError as exc:
        raise ValueError("Install RNA-Puzzles Toolkit Evaluation to use this adapter") from exc
    matches, _ = correspondence(
        read_structure(model, model_ordinal),
        read_structure(reference, reference_ordinal),
        mapping=explicit,
    )

    def translate(residue):
        atoms = {_atom_name(a.name): a.xyz for a in residue.atoms if a.element not in {"H", "D"}}
        return Residue(residue.key, residue.name, atoms, residue.conformer)

    return [(translate(a), translate(b)) for a, b in matches]


def coordinate_pairs(
    model: Path, reference: Path, *,
    model_ordinal=None, reference_ordinal=None, mapping=None, evaluation=False,
):
    matcher = _match_evaluation if evaluation else _match_local
    matches = matcher(model, reference, model_ordinal, reference_ordinal, mapping)
    if not matches:
        raise ValueError("No paired residues")
    arrays = []
    identities = []
    for left, right in matches:
        atoms = sorted(left.atoms.keys() & right.atoms.keys())
        arrays.append(AtomPairs([left.atoms[a] for a in atoms], [right.atoms[a] for a in atoms]))
        identities.append({
            "model": left.key,
            "reference": right.key,
            "model_base": left.name,
            "reference_base": right.name,
            "model_altloc": left.conformer,
            "reference_altloc": right.conformer,
            "atoms": atoms,
        })
    return arrays, identities
