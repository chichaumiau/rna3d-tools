"""Compute directional mean atom displacements after fitting each anchor."""

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class AtomPairs:
    model: np.ndarray
    reference: np.ndarray

    def __post_init__(self):
        model = np.array(self.model, dtype=np.float64, copy=True).reshape((-1, 3))
        reference = np.array(self.reference, dtype=np.float64, copy=True).reshape((-1, 3))
        if model.shape != reference.shape or not (
            np.isfinite(model).all() and np.isfinite(reference).all()
        ):
            raise ValueError("Invalid matched coordinates")
        model.setflags(write=False)
        reference.setflags(write=False)
        object.__setattr__(self, "model", model)
        object.__setattr__(self, "reference", reference)


def _fit(pair: AtomPairs):
    if len(pair.model) < 3:
        return None
    center = pair.model.mean(axis=0)
    target_center = pair.reference.mean(axis=0)
    shifted = pair.model - center
    target = pair.reference - target_center
    left, singular, right = np.linalg.svd(shifted.T @ target)
    if singular[1] <= singular[0] * 1e-12:
        return None
    if np.linalg.det(left @ right) < 0:
        left[:, -1] *= -1
    return center, left @ right, target_center


def rows(pairs: Sequence[AtomPairs]):
    """Yield rows in input order, using a bounded block of fitted anchors."""
    populated = [i for i, pair in enumerate(pairs) if len(pair.model)]
    if not populated:
        for _ in pairs:
            yield [None] * len(pairs), None
        return
    model = np.concatenate([pairs[i].model for i in populated])
    reference = np.concatenate([pairs[i].reference for i in populated])
    counts = np.asarray([len(pairs[i].model) for i in populated])
    starts = np.r_[0, np.cumsum(counts[:-1])]
    spans = dict(zip(populated, zip(starts, starts + counts)))

    # Each transform touches all packed atoms. Limit the largest temporary
    # arrays independently of the number of residues.
    block = max(1, min(4, (1 * 1024 * 1024) // (80 * len(model))))
    for begin in range(0, len(pairs), block):
        end = min(begin + block, len(pairs))
        transforms = []
        indices = {}
        for index in range(begin, end):
            transform = _fit(pairs[index])
            if transform is not None:
                indices[index] = len(transforms)
                transforms.append(transform)
        if transforms:
            centers, rotations, targets = map(np.stack, zip(*transforms))
            delta = (model - centers[:, None, :]) @ rotations
            delta += targets[:, None, :]
            delta -= reference
            distances = np.sqrt(np.sum(delta * delta, axis=-1))
            means = np.add.reduceat(distances, starts, axis=1) / counts
        for index in range(begin, end):
            row = [None] * len(pairs)
            if index not in indices:
                yield row, None
                continue
            fitted = indices[index]
            for site, mean in zip(populated, means[fitted]):
                row[site] = float(mean)
            start, stop = spans[index]
            anchor_distances = distances[fitted, start:stop]
            rmsd = float(np.sqrt(np.mean(anchor_distances * anchor_distances)))
            yield row, rmsd
