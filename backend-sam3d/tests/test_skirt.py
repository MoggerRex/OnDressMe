import unittest

import cv2
import numpy as np

from services.garment_creator import build_pieces, garment_glb, measure_from_photo, pattern_report
from services.patterns.analyzer import GarmentMesh
from services.patterns.lower_segmenter import segment_skirt


def skirt_mask(waist: int, hem: int, height: int = 300) -> np.ndarray:
    """A skirt laid flat: a trapezoid from a waistband `waist` px wide to a hem `hem` px wide."""
    mask = np.zeros((height + 200, max(waist, hem) + 200), np.uint8)
    middle = mask.shape[1] // 2
    corners = np.array([[middle - waist // 2, 100], [middle + waist // 2, 100],
                        [middle + hem // 2, 100 + height], [middle - hem // 2, 100 + height]])
    cv2.fillPoly(mask, [corners.astype(np.int32)], 1)
    return mask.astype(bool)


class SkirtCutTests(unittest.TestCase):
    def test_the_photo_tells_the_cut(self):
        for hem, style in ((300, "recta"), (420, "línea A"), (600, "con vuelo")):
            measures, match = measure_from_photo("skirt", skirt_mask(300, hem), "M")
            self.assertEqual(measures["style"], style)
            self.assertGreater(match, 0.85)

    def test_widths_grow_from_waist_to_hem(self):
        measures, _ = measure_from_photo("skirt", skirt_mask(300, 450), "M")
        widths = measures["profile"]["widths"]
        self.assertAlmostEqual(widths[0], 1.0, places=2)
        self.assertAlmostEqual(widths[-1], 1.5, delta=0.05)
        self.assertTrue(np.all(np.diff(widths) > 0))
        self.assertEqual(measures["waist"], 42)  # the size's waist
        self.assertAlmostEqual(measures["length"], 42, delta=2)  # as long as the waist is wide

    def test_front_and_back_panels_are_cut_and_told_apart(self):
        measures, _ = measure_from_photo("skirt", skirt_mask(300, 420), "M")
        self.assertEqual(set(build_pieces("skirt", measures)), {"skirt_front", "skirt_back"})
        self.assertEqual({p["id"] for p in pattern_report("skirt", measures)}, {"skirt_front", "skirt_back"})
        import trimesh

        mesh = trimesh.load(trimesh.util.wrap_as_stream(garment_glb("skirt", measures)), file_type="glb",
                            force="mesh", process=False)
        garment = GarmentMesh(np.asarray(mesh.vertices), np.asarray(mesh.faces), np.asarray(mesh.visual.uv), None)
        segmentation = segment_skirt(garment)
        centres = garment.vertices[garment.faces].mean(1)
        front = segmentation.labels == segmentation.pieces.index("skirt_front")
        self.assertGreater(centres[front, 2].mean(), 0)  # the front faces the wearer's front (+z)
        self.assertLess(centres[~front, 2].mean(), 0)


if __name__ == "__main__":
    unittest.main()
