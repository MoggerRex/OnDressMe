import io
import unittest

import cv2
import numpy as np
import trimesh
from PIL import Image

from services.patterns.analyzer import GarmentMesh, weld_ids
from services.patterns.segmenter import Segmentation
from services.photo_texture import (
    DINO_REPO,
    LAPEL_DEPTH,
    PhotoError,
    cut_photos,
    garment_mask,
    load_photo,
    _collar_notch,
    _without_lining,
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


class LiningTests(unittest.TestCase):
    def test_the_lining_inside_the_collar_leaves_the_cut_but_the_flaps_stay(self):
        photo = np.full((400, 400, 3), (230, 225, 210), np.uint8)
        photo[90:150, 180:220] = (100, 60, 30)  # lining between the flaps
        mask = np.zeros((400, 400), bool)
        mask[60:400, 40:360] = True
        kept, patch = _without_lining(photo, mask, (200.0, 60.0))
        self.assertFalse(kept[120, 200])  # the lining
        self.assertTrue(kept[70, 200])  # the collar's cloth above it stays (the upper fronts show it)
        self.assertTrue(kept[120, 120])  # a flap
        self.assertTrue(kept[120, 165])  # the collar beside the lining
        self.assertEqual(tuple(photo[patch[1], patch[0]]), (230, 225, 210))

    def test_the_outline_runs_down_the_flaps_to_a_v_at_the_zipper(self):
        mask = np.zeros((400, 400), bool)
        mask[60:400, 40:360] = True
        kept = mask.copy()
        kept[60:150, 180:221] = False  # the lining, down to the top of the zipper
        outline, notch = _collar_notch(mask, kept, 200.0)
        self.assertFalse(outline[70, 200])  # the back collar seen from inside
        self.assertFalse(outline[140, 200])  # the tip of the V, at the zipper
        self.assertTrue(outline[140, 182])  # beside the tip: the flaps close in
        self.assertTrue(outline[70, 120])  # the collar beyond the flaps
        self.assertTrue(outline[200, 200])  # below the V
        self.assertFalse((notch & outline).any())

    def test_a_blazer_loses_the_lining_down_its_lapels_to_the_button(self):
        photo = np.full((400, 400, 3), (90, 60, 45), np.uint8)
        lining = np.array([[160, 75], [240, 75], [200, 250]])  # below the back collar
        cv2.fillPoly(photo, [lining], (25, 25, 30))
        mask = np.zeros((400, 400), bool)
        mask[60:400, 40:360] = True
        kept, _ = _without_lining(photo, mask, (200.0, 60.0), LAPEL_DEPTH)
        self.assertFalse(kept[230, 200])  # deep down the V
        self.assertTrue(kept[300, 200])  # below the button
        outline, notch = _collar_notch(mask, kept, 200.0, depth=LAPEL_DEPTH)
        self.assertFalse(outline[200, 200])
        self.assertTrue(outline[200, 150])  # a lapel
        self.assertTrue(outline[300, 200])
        self.assertFalse((notch & outline).any())

    def test_a_collar_without_lining_is_left_alone(self):
        photo = np.full((400, 400, 3), (230, 225, 210), np.uint8)
        mask = np.zeros((400, 400), bool)
        mask[60:400, 40:360] = True
        kept, patch = _without_lining(photo, mask, (200.0, 60.0))
        self.assertTrue(np.array_equal(kept, mask))
        self.assertIsNone(patch)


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

    def test_the_lining_is_plain_cloth_facing_inwards(self):
        mesh, _ = tube()
        atlas = np.zeros((64, 64, 3), np.uint8)
        atlas[:] = (100, 150, 50)
        uv = np.full((len(mesh.faces), 3, 2), 0.5)
        glb = textured_glb(mesh, atlas, uv, lining=True)
        loaded = trimesh.load(io.BytesIO(glb), file_type="glb", force="mesh", process=False)
        count = len(mesh.faces)
        self.assertEqual(len(loaded.faces), 2 * count)
        self.assertTrue(np.allclose(loaded.face_normals[count:], -loaded.face_normals[:count], atol=1e-4))
        texture = np.asarray(loaded.visual.material.baseColorTexture)
        inside = loaded.visual.uv[loaded.faces[count:]].mean(axis=(0, 1))
        pixel = texture[int((1 - inside[1]) * 63), int(inside[0] * (texture.shape[1] - 1))]
        self.assertEqual(pixel[:3].tolist(), [80, 120, 40])

    def test_a_studio_backdrop_leaves_no_halo_between_the_legs_nor_hem_shadow(self):
        photo = np.full((900, 600, 3), 240, np.uint8)
        legs = np.array([[200, 100], [400, 100], [430, 800], [330, 800], [300, 350], [270, 800], [170, 800]])
        cv2.fillPoly(photo, [legs], (35, 55, 90))
        photo[801:822, 175:265] = 195  # soft shadow under one hem
        photo[130:136, 210:390] = 255  # a thin white trim near the top
        mask = garment_mask(photo)
        truth = cv2.fillPoly(np.zeros((900, 600), np.uint8), [legs], 1).astype(bool)
        self.assertLess((mask & ~truth).sum(), 0.01 * truth.sum())
        self.assertGreater((mask & truth).sum(), 0.98 * truth.sum())
        self.assertFalse(mask[600, 300])  # backdrop between the legs
        self.assertFalse(mask[815, 220])  # the shadow
        self.assertTrue(mask[133, 300])  # the trim stays

    def test_a_gradient_backdrop_with_a_soft_shadow_is_removed(self):
        height, width = 900, 600
        y, x = np.mgrid[0:height, 0:width].astype(float)
        grey = 225 - 55 * y / height - 25 * ((x / width - 0.5) ** 2)
        photo = np.repeat(grey[..., None], 3, axis=2)
        short = np.array([[170, 320], [430, 320], [450, 620], [330, 640], [300, 480], [270, 640], [150, 620]])
        shape = cv2.fillPoly(np.zeros((height, width), np.uint8), [short], 1)
        halo = cv2.GaussianBlur(cv2.dilate(shape, np.ones((31, 31), np.uint8)).astype(float), (51, 51), 15)
        photo -= (28 * halo * (1 - shape))[..., None]
        photo[shape > 0] = (120, 85, 70)
        photo += np.random.default_rng(0).normal(0, 0.8, (height, width, 1))
        mask = garment_mask(np.clip(photo, 0, 255).astype(np.uint8))
        truth = shape.astype(bool)
        self.assertLess((mask & ~truth).sum(), 0.02 * truth.sum())
        self.assertGreater((mask & truth).sum(), 0.98 * truth.sum())
        self.assertFalse(mask[600, 300])  # backdrop between the legs

    def test_on_the_apps_green_backdrop_the_colour_alone_is_the_garment(self):
        photo = np.full((500, 400, 3), (0, 177, 64), np.uint8)
        cv2.rectangle(photo, (100, 80), (300, 420), (95, 70, 55), -1)
        photo[20:24, 20:24] = (200, 200, 200)  # a speck of the old background
        mask = garment_mask(photo)
        self.assertTrue(mask[100:420, 100:300].all())
        self.assertEqual(int(mask.sum()), 200 * 340 + 201 + 340)  # cv2 rectangles include both ends
        self.assertFalse(mask[22, 22])

    def test_a_photo_without_a_garment_is_refused(self):
        mesh, segmentation = tube()
        blank = np.full((300, 300, 3), 128, np.uint8)
        with self.assertRaises(PhotoError):
            cut_photos(mesh, segmentation, blank, blank, {})


if __name__ == "__main__":
    unittest.main()
