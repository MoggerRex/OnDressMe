import unittest
from pathlib import Path

import numpy as np
import trimesh

from services.body_skeleton import _attached_to_elbows
from services.garment_pipeline import read_garment_scene
from services.patterns.analyzer import GarmentMesh, from_scene, weld_ids
from services.patterns.editor import apply_edits, parse_edits
from services.patterns.lower_segmenter import LEG_PIECES, segment_lower
from services.patterns.sewing import split_pieces
from services.patterns.sewing_lower import _own_side, held_faces, main_faces_of, waist_pins
from services.patterns.validation import validate

SHORT = Path(__file__).resolve().parents[3] / "Ropa_buena" / "Short1.obj"


def two_tubes_and_a_button():
    """A waist tube plus a loose tiny part, both in one mesh."""
    tube = trimesh.creation.cylinder(radius=0.2, height=0.6, sections=48)
    tube.update_faces(np.abs(tube.face_normals[:, 2]) < 0.5)
    tube.remove_unreferenced_vertices()
    for _ in range(2):
        tube = trimesh.Trimesh(*trimesh.remesh.subdivide(tube.vertices, tube.faces))
    button = trimesh.creation.icosphere(subdivisions=1, radius=0.01)
    button.apply_translation([0.0, 0.5, 0.0])
    points = np.asarray(tube.vertices)[:, [0, 2, 1]]  # upright along y
    mesh = trimesh.util.concatenate([trimesh.Trimesh(points, tube.faces), button])
    vertices = np.asarray(mesh.vertices)
    return GarmentMesh(vertices, np.asarray(mesh.faces), None, weld_ids(vertices))


class LoosePartTests(unittest.TestCase):
    def test_a_button_is_not_simulated_and_the_top_opening_is_held(self):
        mesh = two_tubes_and_a_button()
        main = held_faces(mesh, main_faces_of(mesh))
        self.assertEqual(int((~main).sum()), 80)  # the button's faces
        pins = waist_pins(mesh, main)
        self.assertGreater(len(pins), 12)
        self.assertGreater(float(mesh.welded_vertices[pins, 1].min()), 0.25)


class ArmMaskTests(unittest.TestCase):
    def test_a_hip_patch_labelled_as_arm_stays_in_the_body(self):
        arm = trimesh.creation.icosphere(subdivisions=1, radius=0.05)
        hip = arm.copy()
        hip.apply_translation([1.0, 0.0, 0.0])
        both = trimesh.util.concatenate([arm, hip])
        landmarks = {"left-elbow": np.zeros(3), "right-elbow": np.zeros(3)}
        kept = _attached_to_elbows(
            np.asarray(both.vertices), np.asarray(both.faces), np.ones(len(both.vertices), bool), landmarks
        )
        self.assertTrue(kept[: len(arm.vertices)].all())
        self.assertFalse(kept[len(arm.vertices):].any())


class OwnSideTests(unittest.TestCase):
    def test_a_wide_leg_is_squeezed_to_its_side_not_flattened_into_a_sheet(self):
        # A leg tube whose centre is 6 cm from the middle plane and 10 cm in radius.
        angles, heights = np.meshgrid(np.linspace(0, 2 * np.pi, 40), np.linspace(0, 0.8, 30))
        own = (0.06 + 0.10 * np.cos(angles)).ravel()
        moved = _own_side(own, heights.ravel(), np.full(own.size, 0.02))
        self.assertGreaterEqual(float(moved.min()), 0.02 - 1e-9)
        self.assertAlmostEqual(float(moved.max()), 0.16, places=6)  # the outer side stays
        self.assertLess(float((moved < 0.0201).mean()), 0.1)  # no sheet piled on the plane
        self.assertTrue(np.all(np.diff(np.sort(own)) >= 0))
        self.assertTrue(np.all(np.diff(moved[np.argsort(own, kind="stable")]) > -1e-9))

    def test_a_narrow_leg_is_left_alone(self):
        own = np.linspace(0.05, 0.15, 200)
        heights = np.linspace(0, 0.8, 200)
        np.testing.assert_allclose(_own_side(own, heights, np.full(200, 0.02)), own)


@unittest.skipUnless(SHORT.is_file(), "falta el short de prueba en Ropa_buena")
class RealShortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mesh = from_scene(read_garment_scene(SHORT.read_bytes(), SHORT.name)[0])
        cls.pieces = segment_lower(cls.mesh)

    def test_the_uv_pattern_gives_front_and_back_of_each_leg(self):
        self.assertEqual(self.pieces.method, "uv")
        self.assertTrue(set(LEG_PIECES) <= set(self.pieces.pieces))

    def test_geometry_agrees_with_the_designer_on_most_faces(self):
        bare = GarmentMesh(self.mesh.vertices, self.mesh.faces, None, weld_ids(self.mesh.vertices))
        by_geometry = segment_lower(bare)
        names = lambda s: np.array(s.pieces)[s.labels]
        legs = names(by_geometry) != "waistband"
        self.assertGreater(float((names(by_geometry)[legs] == names(self.pieces)[legs]).mean()), 0.85)

    def test_seams_are_stitched_and_edits_do_not_open_them(self):
        faces, source, piece_of, sew = split_pieces(self.mesh, self.pieces)
        self.assertTrue(np.all(source[sew[:, 0]] == source[sew[:, 1]]))
        self.assertTrue(np.all(piece_of[sew[:, 0]] != piece_of[sew[:, 1]]))

        edits = parse_edits({name: {"width": 1.2, "length": 1.2} for name in LEG_PIECES})
        edited = apply_edits(self.mesh.vertices, self.mesh.faces, self.mesh.weld, self.pieces, edits)
        report = validate(self.mesh.vertices, edited, self.mesh.faces, self.mesh.weld, self.pieces)
        self.assertLess(report["max_seam_gap"], 1e-5)
        self.assertLess(edited[:, 1].min(), self.mesh.vertices[:, 1].min() - 0.02)  # longer
        top = self.mesh.vertices[:, 1] > self.mesh.vertices[:, 1].max() - 0.01
        self.assertLess(float(np.abs(edited[top] - self.mesh.vertices[top]).max()), 0.005)  # waist kept


if __name__ == "__main__":
    unittest.main()
