"""Check NUCLSQ against analytic and independently evaluated residuals."""

import csv
from math import dist, isclose
import os
from pathlib import Path
import subprocess
import tempfile

from make_fixture import write_deck


ROOT = Path(__file__).resolve().parents[1]


def run(input_path, output, cycles):
    java_home = os.environ.get("JAVA_HOME")
    java = Path(java_home, "bin/java") if java_home else "java"
    jar = Path(os.environ.get("NUCLSQ_JAR", ROOT / "build/nuclsq.jar"))
    return subprocess.run([java, "-Xms32m", "-Xmx256m", "-jar", jar, input_path, output, str(cycles)],
                          capture_output=True, text=True, timeout=30)


def coordinates(rows):
    return [tuple(float(line[col:col + 10]) for col in (18, 28, 38)) for line in rows]


def independent_distance_trace(input_path, output):
    rows = (input_path / "LSQ.INP").read_text().splitlines()
    control = (input_path / "LSQ.DAT").read_text().splitlines()
    atoms, distances = map(int, control[2].split()[:2])
    points = coordinates(rows[:atoms])
    weights = [float(control[7].split()[3]) / float(x) for x in control[7].split()[4:]]
    dampings = [float(x) for x in (output / "LSQ.DAT").read_text().splitlines()[13].split()[1:]]
    shifts = [[float(x) for x in line.split()][1:-1] for line in (output / "SHFTS.BIN").read_text().splitlines()]
    restraints = []
    for line in rows[atoms:atoms + distances]:
        _, a, b, target, kind = line.split()
        restraints.append((int(a) - 1, int(b) - 1, float(target), weights[int(kind) - 1]))
    expected_trace = []
    for damping, shift in zip(dampings, shifts):
        expected_trace.append(sum(((target - dist(points[a], points[b])) * weight) ** 2
                                  for a, b, target, weight in restraints) / distances)
        for index, point in enumerate(points):
            points[index] = tuple(value + damping * shift[3 * index + axis] for axis, value in enumerate(point))
    with (output / "trace.tsv").open(newline="") as stream:
        actual = [float(row["weighted_mean_squared_distance_error"]) for row in csv.DictReader(stream, delimiter="\t")]
    assert len(actual) == len(expected_trace)
    for calculated, observed in zip(expected_trace, actual):
        assert isclose(calculated, observed, rel_tol=0.0001, abs_tol=1e-5), (calculated, observed)
    final = coordinates((output / "ATOMS.hd").read_text().splitlines())
    assert len(points) == len(final)
    assert all(dist(x, y) < 0.00012 for x, y in zip(points, final))
    return actual


def main():
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        fixture = base / "two atoms"
        atoms = [("G", 1, "C1'", (0, 0, 0)), ("G", 1, "C4'", (1.5, 0, 0))]
        write_deck(fixture, "analytical two-atom test", atoms, [(1, 2, 1.4, 1)])
        result = run(fixture, base / "analytic result", 4)
        assert result.returncode == 0, result.stderr
        trajectory = independent_distance_trace(fixture, base / "analytic result")
        contraction = 1 - 0.35 * 200 / 201
        for cycle, value in enumerate(trajectory):
            assert isclose(value, contraction ** (2 * cycle), rel_tol=1e-6)

        exact = base / "exact"
        write_deck(exact, "already exact", atoms, [(1, 2, 1.5, 1)])
        result = run(exact, base / "exact result", 2)
        assert result.returncode == 0, result.stderr
        assert independent_distance_trace(exact, base / "exact result") == [0, 0]

        invalid = base / "coincident"
        write_deck(invalid, "invalid coincident control", [atoms[0], atoms[0]], [(1, 2, 1.4, 1)])
        result = run(invalid, base / "invalid result", 2)
        assert result.returncode != 0 and "coincident" in result.stderr, result.stderr
        assert not (base / "invalid result").exists()
        assert not list(base.glob(".nuclsq-*"))

        fixture = ROOT / "examples/1ehz"
        destination = base / "1EHZ"
        result = run(fixture, destination, 6)
        assert result.returncode == 0, result.stderr
        trajectory = independent_distance_trace(fixture, destination)
        assert all(new < old for old, new in zip(trajectory, trajectory[1:]))
        assert trajectory[-1] < trajectory[0] / 60
        assert run(fixture, destination, 6).returncode != 0
        print("Analytic, exact, degenerate and public residual/coordinate cases passed")


if __name__ == "__main__":
    main()
