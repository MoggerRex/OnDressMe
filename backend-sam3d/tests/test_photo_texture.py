import io
import unittest

import numpy as np
import trimesh
from PIL import Image

from services.patterns.analyzer import GarmentMesh, weld_ids
from services.patterns.segmenter import Segmentation
from services.photo_texture import (
    DINO_REPO,
    PhotoError,
    cut_photos,
    load_photo,
    match_faces,
    render_template,
    textured_glb,
)


def mesh_of(vertices, faces, uv):
    vertices = np.asarray(vertices, dtype=float)
    return GarmentMesh(vertices, np.asarray(faces), uv, weld_ids(vertices))


def tube():
    """A flattened open tube: the front half faces +z, the back half -z."""
    angles = np.linspace(0, 2 * np.pi, 49)[:-1]
    levels = np.linspace(0, 1, 21)
    vertices = np.array([[0.4 * np.cos(a), y, 0.1 * np.sin(a)] for y in levels for a in angles])
    faces = []
    for row in range(20):
        for k in range(48):
            a, b = row * 48 + k, row * 48 + (k + 1) % 48
            faces += [[a, a + 48, b], [b, a + 48, b + 48]]
    mesh = mesh_of(vertices, faces, None)
    behind = vertices[mesh.faces][:, :, 2].mean(1) < 0
    return mesh, Segmentation(behind.astype(int), ["front", "back"], "geometry")


def png(image):
    buffer = io.BytesIO()
    Image.fromarray(image).save(buffer, "PNG")
    return buffer.getvalue()


class MatchFacesTests(unittest.TestCase):
    def test_faces_are_found_by_uv_after_vertices_are_split_and_faces_dropped(self):
        rng = np.random.default_rng(0)
        uv = rng.random((300, 2))
        faces = np.arange(300).reshape(100, 3)
        source = mesh_of(rng.random((300, 3)), faces, uv)
        # Drop a face, reverse the order and start each face at another corner.
        kept = np.arange(1, 100)[::-1]
        split = np.roll(faces[kept], 1, axis=1).ravel()
        fitted = mesh_of(source.vertices[split], np.arange(len(split)).reshape(-1, 3), uv[split])
        match = match_faces(source, fitted)
        found = source.faces[match[..., 0], match[..., 1]]
        self.assertTrue(np.array_equal(found, split.reshape(-1, 3)))

    def test_a_different_mesh_is_rejected(self):
        rng = np.random.default_rng(1)
        faces = np.arange(30).reshape(10, 3)
        source = mesh_of(rng.random((30, 3)), faces, rng.random((30, 2)))
        other = mesh_of(rng.random((27, 3)), faces[:9], rng.random((27, 2)))
        self.assertIsNone(match_faces(source, other))


@unittest.skipUnless(DINO_REPO.is_dir(), "falta DINOv2 en la caché de torch hub")
class CutPhotoTests(unittest.TestCase):
    def test_each_side_takes_its_own_photo_and_the_garment_keeps_its_shape(self):
        mesh, segmentation = tube()
        photos = []
        for back, color in ((False, (200, 30, 30)), (True, (30, 30, 200))):
            mask = render_template(mesh, back)[1]
            photo = np.full((*mask.shape, 3), 220, np.uint8)
            photo[mask] = color
            photos.append(load_photo(png(photo)))
        atlas, uv, previews = cut_photos(
            mesh, segmentation, *photos, {"front": "#00ff00", "back": "#ffff00"}
        )
        self.assertEqual(len(previews), 2)
        height, width = atlas.shape[:2]
        centres = uv.mean(axis=1)
        pixels = atlas[
            ((1 - centres[:, 1]) * (height - 1)).astype(int), (centres[:, 0] * (width - 1)).astype(int)
        ].astype(int)
        red = pixels[:, 0] > pixels[:, 2]
        self.assertGreater(float(red[segmentation.labels == 0].mean()), 0.98)
        self.assertLess(float(red[segmentation.labels == 1].mean()), 0.02)

        glb = textured_glb(mesh, atlas, uv)
        loaded = trimesh.load(io.BytesIO(glb), file_type="glb", force="mesh")
        self.assertEqual(len(loaded.faces), len(mesh.faces))
        self.assertTrue(np.allclose(loaded.bounds, [mesh.vertices.min(0), mesh.vertices.max(0)], atol=1e-5))

    def test_a_photo_without_a_garment_is_refused(self):
        mesh, segmentation = tube()
        blank = np.full((300, 300, 3), 128, np.uint8)
        with self.assertRaises(PhotoError):
            cut_photos(mesh, segmentation, blank, blank, {})


if __name__ == "__main__":
    unittest.main()
