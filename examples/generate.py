"""Build the offline example from RNAView's public 1EHZ outputs."""
import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("rnaml", type=Path)
parser.add_argument("identity", type=Path)
args = parser.parse_args()
source = args.rnaml.read_text(encoding="utf-8")
identity = json.loads(args.identity.read_text(encoding="utf-8"))
record = {name: identity[name] for name in ("schema_version", "model", "residues")}
print("window.RNAML_EXAMPLE = " + json.dumps(source, ensure_ascii=True) + ";")
print("window.RNAML_IDENTITY = " + json.dumps(record, ensure_ascii=True, separators=(",", ":")) + ";")
