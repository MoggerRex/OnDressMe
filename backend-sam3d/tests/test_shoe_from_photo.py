import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import trimesh
from PIL import Image

from services import shoe_from_photo
from services.garment_pipeline import GarmentPipelineError, load_garment_mesh
from services.shoe_fit import support_plane
from tests.test_shoe_fit import FOOT_LENGTH, landmarks, make_body_with_feet, make_shoe

JORDAN = Path(__file__).resolve().parents[2].parent / "Ropa_fotos_prueba" / "Jordan AJ Retro 3 OG.avif"


def textured_shoe():
    """Zapato con textura (como el de SF3D): Y arriba, punta con el cuello del talón más alto."""
    shoe = make_shoe()
    uv = (shoe.vertices[:, [0, 2]] - shoe.vertices[:, [0, 2]].min(axis=0)) / np.ptp(shoe.vertices[:, [0, 2]], axis=0)
    image = Image.fromarray(np.random.default_rng(1).integers(0, 255, (8, 8, 3), dtype=np.uint8))
    shoe.visual = trimesh.visual.TextureVisuals(uv=uv, image=image)
    return shoe


def dense_shoe():
    """make_shoe con muchos vértices (una malla de SF3D tiene miles)."""
    parts = []
    for box, move in ((trimesh.creation.box(extents=[0.10, 0.04, 0.30]), [0.0, 0.02, 0.0]),
                      (trimesh.creation.box(extents=[0.10, 0.10, 0.08]), [0.0, 0.09, -0.11])):
        for _ in range(4):
            box = trimesh.Trimesh(*trimesh.remesh.subdivide(box.vertices, box.faces), process=False)
        box.apply_translation(move)
        parts.append(box)
    return trimesh.util.concatenate(parts)


def scene_of(mesh, yaw=0.0, scale=1.0, shift=(0.0, 0.0, 0.0)):
    mesh = mesh.copy()
    mesh.apply_transform(trimesh.transformations.rotation_matrix(np.radians(yaw), [0, 1, 0]))
    mesh.apply_scale(scale)
    mesh.apply_translation(shift)
    return trimesh.Scene(mesh)


def merged(scene):
    return trimesh.util.concatenate([g for g in scene.dump() if isinstance(g, trimesh.Trimesh)])


class LooksLikePhotoTest(unittest.TestCase):
    def test_recognises_images_and_not_meshes(self):
        self.assertTrue(shoe_from_photo.looks_like_photo(b"\xff\xd8\xff\xe0" + b"0" * 20))
        self.assertTrue(shoe_from_photo.looks_like_photo(b"\x89PNG\r\n\x1a\n" + b"0" * 20))
        self.assertTrue(shoe_from_photo.looks_like_photo(b"RIFF\x00\x00\x00\x00WEBPVP8 "))
        self.assertTrue(shoe_from_photo.looks_like_photo(b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00"))
        self.assertFalse(shoe_from_photo.looks_like_photo(b"glTF\x02\x00\x00\x00" + b"0" * 20))
        self.assertFalse(shoe_from_photo.looks_like_photo(b"# Wavefront obj\nv 0 0 0\n"))
        self.assertFalse(shoe_from_photo.looks_like_photo(b""))


class CanonicalizeShoeTest(unittest.TestCase):
    def check(self, scene):
        result = shoe_from_photo.canonicalize_shoe(scene)
        points = merged(result).vertices
        length = np.ptp(points[:, 2])
        self.assertAlmostEqual(length, shoe_from_photo.SHOE_LENGTH_METERS, places=4)
        self.assertAlmostEqual(points[:, 1].min(), 0.0, places=6)  # suela en Y=0
        self.assertAlmostEqual((points[:, 0].min() + points[:, 0].max()) / 2, 0.0, places=4)
        self.assertAlmostEqual((points[:, 2].min() + points[:, 2].max()) / 2, 0.0, places=4)
        # el cuello (parte alta) queda del lado del talón (-Z): la punta mira a +Z
        tall = points[points[:, 1] > 0.6 * points[:, 1].max()]
        self.assertLess(tall[:, 2].mean(), 0.0)
        return result

    def test_any_yaw_scale_and_position_ends_toe_forward(self):
        for yaw in (0, 37, 90, 180, 251, -90):
            with self.subTest(yaw=yaw):
                self.check(scene_of(make_shoe(), yaw=yaw, scale=3.4, shift=(0.5, 0.2, -0.3)))

    def test_a_tilted_sole_is_levelled_flat_on_the_floor(self):
        # SF3D saca la suela inclinada (cabeceo y alabeo): el zapato debe pisar plano.
        for pitch, roll in ((12, 0), (0, -9), (10, 8), (-14, 6)):
            with self.subTest(pitch=pitch, roll=roll):
                tilt = trimesh.transformations.euler_matrix(np.radians(pitch), 0.0, np.radians(roll), "sxyz")[:3, :3]
                shoe = dense_shoe()
                shoe.vertices = np.asarray(shoe.vertices) @ tilt.T
                points = merged(shoe_from_photo.canonicalize_shoe(scene_of(shoe, yaw=40, scale=2.0))).vertices
                bottom = points[points[:, 1] < 0.002]  # lo que toca el suelo es toda la planta de la suela
                self.assertGreater(len(bottom), 100)
                self.assertGreater(float(np.ptp(bottom[:, 2])), 0.9 * shoe_from_photo.SHOE_LENGTH_METERS)
                self.assertGreater(float(np.ptp(bottom[:, 0])), 0.07)

    def test_texture_survives(self):
        result = self.check(scene_of(textured_shoe(), yaw=120, scale=2.0))
        geometry = next(iter(result.geometry.values()))
        self.assertIsNotNone(geometry.visual.uv)
        self.assertIsNotNone(getattr(geometry.visual.material, "image", None) or geometry.visual.material.baseColorTexture)

    def test_export_is_a_single_glb_mesh(self):
        glb = shoe_from_photo.canonicalize_shoe(scene_of(textured_shoe(), yaw=30)).export(file_type="glb")
        self.assertEqual(glb[:4], b"glTF")
        loaded = trimesh.load(trimesh.util.wrap_as_stream(glb), file_type="glb", force="scene")
        self.assertEqual(len(loaded.geometry), 1)

    def test_empty_scene_is_rejected(self):
        with self.assertRaises(GarmentPipelineError):
            shoe_from_photo.canonicalize_shoe(trimesh.Scene())


class FitOnFeetTest(unittest.TestCase):
    def test_canonical_single_shoe_is_mirrored_onto_both_feet(self):
        glb = shoe_from_photo.canonicalize_shoe(scene_of(textured_shoe(), yaw=200, scale=2.5)).export(file_type="glb")
        body = make_body_with_feet()
        result = load_garment_mesh(glb, "zapato.glb", body, "shoes", body_landmarks=landmarks())
        self.assertEqual(result.metrics["fit_shoe_layout"], "single_mirrored")
        points = merged(result.scene).vertices
        self.assertGreater((points[:, 0] > 0).sum(), 8)
        self.assertGreater((points[:, 0] < 0).sum(), 8)
        # largo cercano al del pie y apoyado en el suelo del pie
        for side in (points[points[:, 0] > 0], points[points[:, 0] < 0]):
            self.assertAlmostEqual(np.ptp(side[:, 2]), 1.18 * FOOT_LENGTH, delta=0.06)
        self.assertAlmostEqual(points[:, 1].min(), result.metrics["fit_sole_y"], places=3)


class SoleFollowsTheFootTest(unittest.TestCase):
    """La suela queda con la misma inclinación que la planta del pie, y apoyada en ella."""

    def test_shoe_sole_matches_the_tilted_foot_sole(self):
        glb = shoe_from_photo.canonicalize_shoe(scene_of(dense_shoe(), yaw=70, scale=2.0)).export(file_type="glb")
        for pitch, roll in ((0, 0), (10, 0), (-8, 0), (0, 7), (9, -6)):
            with self.subTest(pitch=pitch, roll=roll):
                body = make_body_with_feet(pitch=pitch, roll=roll)
                result = load_garment_mesh(glb, "zapato.glb", body, "shoes", body_landmarks=landmarks())
                points = merged(result.scene).vertices
                bodies = np.asarray(body.vertices)
                for sign in (-1, 1):
                    foot_normal, foot_point = support_plane(bodies[(bodies[:, 0] * sign > 0.04) & (bodies[:, 1] < 0.09)], cells=16)
                    shoe = points[points[:, 0] * sign > 0.0]
                    shoe_normal, _ = support_plane(shoe)
                    # el cabeceo se sigue; el alabeo lateral no (la suela no se vuelca de lado)
                    self.assertAlmostEqual(float(np.degrees(np.arctan2(shoe_normal[2], shoe_normal[1]))),
                                           float(np.degrees(np.arctan2(foot_normal[2], foot_normal[1]))), delta=2.5)
                    self.assertAlmostEqual(float(np.degrees(np.arctan2(shoe_normal[0], shoe_normal[1]))), 0.0, delta=2.0)
                    # y la suela toca el plano de la planta (no flota ni lo atraviesa)
                    self.assertAlmostEqual(float(shoe[:, 1].min() - bodies[(bodies[:, 0] * sign > 0.04)][:, 1].min()), 0.0, delta=0.02)
        self.assertIn("fit_foot_tilt_deg", result.metrics)


class GenerationErrorsTest(unittest.TestCase):
    def test_missing_sf3d_gives_a_clear_error(self):
        with mock.patch.object(shoe_from_photo, "SF3D_PYTHON", Path("no-existe.exe")):
            with self.assertRaises(GarmentPipelineError) as raised:
                shoe_from_photo._run_sf3d(b"x", Path(tempfile.gettempdir()))
        self.assertIn("SF3D", str(raised.exception))

    def test_empty_photo_is_rejected(self):
        with self.assertRaises(GarmentPipelineError):
            shoe_from_photo.shoe_glb_from_photo(b"")


@unittest.skipUnless(shoe_from_photo.available(), "SF3D no está instalado")
class RunnerCutoutTest(unittest.TestCase):
    """Lee AVIF y recorta con el Python de SF3D (el entorno sam3d no trae el lector AVIF)."""

    def run_cutout(self, photo_path):
        code = (
            "import sys;sys.path.insert(0, sys.argv[1]);import sf3d_runner as r;from pathlib import Path;"
            "img, share = r.cut_out_shoe(Path(sys.argv[2]));print(img.mode, img.size[0], round(share, 3))"
        )
        runner_dir = str(Path(shoe_from_photo.RUNNER).parent)
        done = subprocess.run([str(shoe_from_photo.SF3D_PYTHON), "-c", code, runner_dir, str(photo_path)],
                              capture_output=True, text=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr[-800:])
        return done.stdout.split()

    def test_avif_with_transparent_background_keeps_its_cutout(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "zapato.avif"
            rgba = np.zeros((200, 300, 4), np.uint8)
            rgba[80:160, 40:260] = (200, 30, 30, 255)
            code = (f"import pillow_avif;from PIL import Image;import numpy as np;"
                    f"Image.fromarray(np.load(r'{folder}/a.npy'),'RGBA').save(r'{path}')")
            np.save(Path(folder) / "a.npy", rgba)
            made = subprocess.run([str(shoe_from_photo.SF3D_PYTHON), "-c", code], capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stderr[-500:])
            mode, _, share = self.run_cutout(path)
        self.assertEqual(mode, "RGBA")
        self.assertAlmostEqual(float(share), (80 * 220) / (200 * 300), delta=0.03)

    @unittest.skipUnless(JORDAN.is_file(), "falta la foto de prueba del Jordan")
    def test_real_jordan_photo_is_read(self):
        mode, _, share = self.run_cutout(JORDAN)
        self.assertEqual(mode, "RGBA")
        self.assertGreater(float(share), 0.2)


@unittest.skipUnless(
    os.environ.get("ONDRESSME_RUN_SF3D") == "1" and shoe_from_photo.available() and JORDAN.is_file(),
    "prueba lenta con el modelo real: define ONDRESSME_RUN_SF3D=1",
)
class RealJordanTest(unittest.TestCase):
    def test_jordan_photo_becomes_a_fitted_pair(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(shoe_from_photo, "CACHE_DIR", Path(folder)):
            glb = shoe_from_photo.shoe_glb_from_photo(JORDAN.read_bytes())
        scene = trimesh.load(trimesh.util.wrap_as_stream(glb), file_type="glb", force="scene")
        points = merged(scene).vertices
        self.assertAlmostEqual(np.ptp(points[:, 2]), shoe_from_photo.SHOE_LENGTH_METERS, places=3)
        self.assertGreater(np.ptp(points[:, 1]), 0.08)  # un Jordan es alto
        result = load_garment_mesh(glb, "zapato.glb", make_body_with_feet(), "shoes", body_landmarks=landmarks())
        self.assertEqual(result.metrics["fit_shoe_layout"], "single_mirrored")


if __name__ == "__main__":
    unittest.main()
