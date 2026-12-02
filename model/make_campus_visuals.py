"""Rebuild the display-only campus meshes from the bundled STL files (NumPy)."""

from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
FACET = np.dtype([("normal", "<f4", 3), ("points", "<f4", (3, 3)), ("attr", "<u2")])


def simplify(path):
    triangles = np.fromfile(path, dtype=FACET, offset=84)["points"]
    points = triangles.reshape(-1, 3).astype(np.float64)
    cell = np.ptp(points, axis=0).max() / 25
    keys = np.floor((points - points.min(axis=0)) / cell).astype(np.int32)
    _, inverse, counts = np.unique(
        keys, axis=0, return_inverse=True, return_counts=True
    )
    inverse = inverse.ravel()
    vertices = np.column_stack(
        [np.bincount(inverse, weights=axis) / counts for axis in points.T]
    )
    faces = inverse.reshape(-1, 3)
    faces = faces[
        (faces[:, 0] != faces[:, 1])
        & (faces[:, 1] != faces[:, 2])
        & (faces[:, 2] != faces[:, 0])
    ]
    _, keep = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
    return vertices.astype("float32"), faces[np.sort(keep)].astype("int32")


if __name__ == "__main__":
    arrays = {}
    for path in sorted((ROOT / "assets").glob("*.stl")):
        verts, faces = simplify(path)
        arrays[path.stem + "_v"], arrays[path.stem + "_f"] = verts, faces
    np.savez_compressed(ROOT / "campus_visuals.npz", **arrays)
