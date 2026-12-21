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
    """Yield one row and the anchor RMSD, using null for undefined values."""
    for anchor_index, anchor in enumerate(pairs):
        transform = _fit(anchor)
        if transform is None:
            yield [None] * len(pairs), None
            continue
        center, rotation, target_center = transform
        row = []
        rmsd = None
        for site_index, site in enumerate(pairs):
            if not len(site.model):
                row.append(None)
                continue
            delta = (site.model - center) @ rotation + target_center - site.reference
            distances = np.sqrt(np.sum(delta * delta, axis=1))
            row.append(float(distances.mean()))
            if site_index == anchor_index:
                rmsd = float(np.sqrt(np.mean(distances * distances)))
        yield row, rmsd
