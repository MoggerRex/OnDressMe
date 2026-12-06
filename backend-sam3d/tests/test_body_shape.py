import os
import unittest
from unittest.mock import patch

import numpy as np
import trimesh

from services.body_shape import FACTOR_RANGES, NEUTRAL, sculpt
from services.bust import breast_proportions, measure_bust, refine_region, shape_bust
from tests.test_garment_types import make_body_with_arms


def body():
    mesh, landmarks = make_body_with_arms()
    landmarks = dict(landmarks)
    shoulder = (landmarks["left-shoulder"] + landmarks["right-shoulder"]) / 2
    landmarks.setdefault("neck", shoulder + [0.0, 0.03, 0.0])
    landmarks["nose"] = landmarks["neck"] + [0.0, 0.12, 0.1]  # faces +z
    return np.asarray(mesh.vertices), np.asarray(mesh.faces), landmarks


class SculptTests(unittest.TestCase):
    def test_neutral_factors_change_nothing(self):
        vertices, faces, landmarks = body()
        np.testing.assert_array_equal(sculpt(vertices, faces, landmarks, NEUTRAL), vertices)

    def test_bigger_arms_widen_the_arms_and_not_the_legs(self):
        vertices, faces, landmarks = body()
        result = sculpt(vertices, faces, landmarks, {"arms": 1.5})
        shoulder, elbow = landmarks["left-shoulder"], landmarks["left-elbow"]
        middle = (shoulder + elbow) / 2
        arm = np.linalg.norm(vertices - middle, axis=1) < 0.06
        spread = lambda points: float(np.ptp(points[arm, 2]))
        self.assertGreater(spread(result), 1.2 * spread(vertices))

        legs = vertices[:, 1] < landmarks["left-knee"][1]
        self.assertLess(float(np.abs(result[legs] - vertices[legs]).max()), 0.005)

    def test_factors_outside_the_limits_are_clamped(self):
        vertices, faces, landmarks = body()
        extreme = sculpt(vertices, faces, landmarks, {"waist": 99.0})
        limit = sculpt(vertices, faces, landmarks, {"waist": FACTOR_RANGES["waist"][1]})
        np.testing.assert_allclose(extreme, limit)


def chest_body():
    """A dense, upright oval torso with the landmarks the bust needs."""
    torso = trimesh.creation.icosphere(subdivisions=5)
    torso.apply_scale([0.16, 0.45, 0.11])
    torso.apply_translation([0.0, 1.2, 0.0])
    point = lambda x, y, z=0.0: np.array([x, y, z])
    landmarks = {
        "neck": point(0.0, 1.5), "nose": point(0.0, 1.65, 0.1),
        "left-hip": point(0.09, 0.9), "right-hip": point(-0.09, 0.9),
        "left-shoulder": point(0.18, 1.45), "right-shoulder": point(-0.18, 1.45),
        "left-elbow": point(0.3, 1.15), "right-elbow": point(-0.3, 1.15),
        "left-wrist": point(0.34, 0.9), "right-wrist": point(-0.34, 0.9),
        "left-knee": point(0.09, 0.5), "right-knee": point(-0.09, 0.5),
        "left-ankle": point(0.09, 0.1), "right-ankle": point(-0.09, 0.1),
    }
    return np.asarray(torso.vertices), np.asarray(torso.faces), landmarks


class BustShapeTests(unittest.TestCase):
    def test_both_sides_are_mirrored_and_only_the_front_moves(self):
        vertices, faces, landmarks = chest_body()
        result, new_faces = shape_bust(vertices, faces, landmarks, 0.07)

        mesh = trimesh.Trimesh(result, new_faces, process=False)
        self.assertTrue(mesh.is_watertight)  # refining opened no cracks
        front = result[:, 2].max()
        self.assertGreater(front, vertices[:, 2].max() + 0.025)  # projects 0.8 x size
        left = result[result[:, 0] > 0.02, 2].max()
        right = result[result[:, 0] < -0.02, 2].max()
        self.assertAlmostEqual(float(left), float(right), delta=0.006)
        moved = np.linalg.norm(result[: len(vertices)] - vertices, axis=1)
        self.assertLess(float(moved[vertices[:, 2] < -0.05].max()), 0.002)

    def test_a_larger_bust_projects_more_and_hangs_lower(self):
        vertices, faces, landmarks = chest_body()
        small, _ = shape_bust(vertices, faces, landmarks, 0.035)
        large, _ = shape_bust(vertices, faces, landmarks, 0.09)
        # How far out of the oval torso it reaches (1 = on it). The wide breast sits
        # where the narrow oval curves back, so plain depth would hide it.
        outside = lambda p: np.sqrt((p[:, 0] / 0.16) ** 2 + ((p[:, 1] - 1.2) / 0.45) ** 2 + (p[:, 2] / 0.11) ** 2).max()
        self.assertGreater(outside(large), outside(small) + 0.15)
        tip = lambda points: points[np.argmax(np.where(points[:, 0] > 0.02, points[:, 2], -9)), 1]
        self.assertLess(tip(large), tip(small))
        self.assertGreater(breast_proportions(0.09, 0.36)["drop"], breast_proportions(0.035, 0.36)["drop"])

    def test_zero_keeps_the_predicted_chest(self):
        vertices, faces, landmarks = chest_body()
        result, new_faces = shape_bust(vertices, faces, landmarks, 0.0)
        np.testing.assert_array_equal(result, vertices)
        np.testing.assert_array_equal(new_faces, faces)

    def test_refining_part_of_a_mesh_keeps_it_closed(self):
        vertices, faces, _ = chest_body()
        points, new_faces = refine_region(vertices, faces, vertices[:, 2] > 0.05)
        self.assertGreater(len(points), len(vertices))
        self.assertTrue(trimesh.Trimesh(points, new_faces, process=False).is_watertight)


class BustMeasureTests(unittest.TestCase):
    def test_without_the_depth_model_nothing_is_guessed(self):
        vertices, faces, landmarks = body()
        image = np.zeros((64, 48, 3), dtype=np.uint8)
        with patch.dict(os.environ, {"ONDRESSME_DEPTH_MODEL": "no-such-model.onnx"}):
            self.assertIsNone(
                measure_bust(image, image[:, :, 0] > 0, vertices, faces, landmarks, 500.0)
            )


    def test_relief_and_figure_give_the_bust(self):
        import services.bust as bust

        cases = (  # (relief seen in the photo, hips over waist) -> bust
            (0.02, 1.2, 0.0),  # flat chest, a man's waist
            (0.02, 1.4, bust.SMALL_BUST),  # unreadable chest on a woman's figure
            (0.059, 1.35, 0.062),  # medium (Mujer_4)
            (0.072, 1.45, 0.088),  # large (Mujer_3)
            (0.5, 1.4, bust.MAX_BUST),
        )
        for relief, curves, expected in cases:
            with patch.object(bust, "_relief", return_value=relief), \
                    patch.object(bust, "_hip_to_waist", return_value=curves):
                self.assertAlmostEqual(bust.measure_bust(None, None, None, None, None, 1.0), expected, delta=0.001)


if __name__ == "__main__":
    unittest.main()
