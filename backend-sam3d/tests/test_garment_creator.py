import unittest

import cv2
import numpy as np

import services.garment_creator as gc
from services.garment_pipeline import read_garment_scene
from services.patterns.analyzer import boundary_edges, boundary_loops, connected_faces, face_adjacency, from_scene
from services.patterns.lower_segmenter import LEG_PIECES, segment_lower
from services.patterns.segmenter import PIECE_NAMES, segment

SLEEVED = {"front", "back", "sleeve_left_front", "sleeve_left_back", "sleeve_right_front", "sleeve_right_back"}
# Pieces and openings every kind must give to the sewing.
EXPECTED = {
    "tshirt": (SLEEVED, 4),
    "tank": ({"front", "back"}, 4),
    "longsleeve": (SLEEVED, 4),
    "pants": (set(LEG_PIECES), 3),
    "shorts": (set(LEG_PIECES), 3),
}


class GeneratedMeshTests(unittest.TestCase):
    def test_each_kind_cuts_into_its_pieces_and_is_open_only_where_worn(self):
        for kind, (pieces, openings) in EXPECTED.items():
            with self.subTest(kind=kind):
                mesh = from_scene(read_garment_scene(gc.garment_glb(kind, gc.STANDARD[kind]), "a.glb")[0])
                found = (segment_lower if kind in gc.LOWER else segment)(mesh)
                self.assertEqual(found.method, "uv")
                self.assertEqual(set(found.pieces), pieces)
                welded = mesh.welded_faces
                self.assertEqual(int(connected_faces(len(welded), face_adjacency(welded)).max()), 0)
                self.assertEqual(len(boundary_loops(boundary_edges(welded))), openings)
                self.assertTrue(np.all((mesh.uv % 2.0)[:, 1] <= 1.0))

    def test_every_pattern_piece_has_a_name_and_a_closed_outline(self):
        for kind in gc.GARMENT_TYPES:
            for piece in gc.pattern_report(kind, gc.STANDARD[kind]):
                self.assertIn(piece["id"], PIECE_NAMES)
                self.assertGreater(piece["width_cm"], 5)
                ring = np.array(piece["outline"])
                self.assertTrue(np.allclose(ring[0, :2], ring[-1, 2:], atol=0.2))


class ShortSleeveTests(unittest.TestCase):
    def test_cutting_the_long_sleeve_keeps_the_torso_and_leaves_four_openings(self):
        block = gc.STANDARD["longsleeve"]
        full = from_scene(read_garment_scene(gc.garment_glb("longsleeve", block), "a.glb")[0])
        kept = gc.short_sleeve_faces(block, gc.STANDARD["tshirt"]["sleeve"])
        self.assertEqual(len(kept), len(full.faces))
        short = full.welded_faces[kept]
        self.assertEqual(len(boundary_loops(boundary_edges(short))), 4)
        self.assertEqual(int(connected_faces(len(short), face_adjacency(short)).max()), 0)
        self.assertLess(np.abs(full.vertices[np.unique(full.faces[kept]), 0]).max(),
                        0.8 * np.abs(full.vertices[:, 0]).max())
        torso = segment(full).labels < 2  # front and back come first
        self.assertTrue(np.all(kept[torso]))


def pants_outline(outer_edge):
    """A flat pants silhouette; `outer_edge` (shares of the waist) from hem to crotch."""
    inner = np.linspace(0.1, 0.0, 11)
    image = np.zeros((900, 700), np.uint8)
    for sign in (1, -1):
        ring = [(350 + sign * outer_edge[i] * 220, 820 - i * 52) for i in range(11)]
        ring += [(350 + sign * 110, 80), (350, 80)]
        ring += [(350 + sign * inner[i] * 220, 820 - i * 52) for i in range(10, -1, -1)]
        cv2.fillPoly(image, [np.array(ring, np.int32)], 1)
    return image.astype(bool)


class LegShapeTests(unittest.TestCase):
    def test_the_cut_of_the_photo_reaches_the_pattern(self):
        cuts = {
            "recto": [0.62] * 8 + [0.63, 0.64, 0.64],
            "abombado": [0.68, 0.76, 0.82, 0.86, 0.87, 0.85, 0.81, 0.76, 0.71, 0.67, 0.64],
            "acampanado": [0.88, 0.80, 0.70, 0.62, 0.57, 0.55, 0.56, 0.58, 0.61, 0.63, 0.64],
            # Wide, with only a soft curve: between straight and barrel.
            "holgado": [0.68, 0.69, 0.70, 0.71, 0.72, 0.72, 0.72, 0.71, 0.70, 0.68, 0.66],
        }
        for style, outer in cuts.items():
            with self.subTest(style=style):
                measures, match = gc.measure_from_photo("pants", pants_outline(outer))
                self.assertEqual(measures["style"], style)
                self.assertGreater(match, 0.93)
                found = np.array(measures["profile"]["outer"]) / measures["waist"]
                self.assertLess(np.abs(found - outer)[1:-1].max(), 0.04)


class SlantedHemTests(unittest.TestCase):
    def test_slanted_hems_do_not_read_as_a_narrow_bottom(self):
        image = np.zeros((600, 600), np.uint8)
        for sign in (1, -1):
            # The inner corner of each hem is 30 px lower than the outer one.
            ring = [(300 + sign * 130, 130), (300, 130), (300, 330), (300 + sign * 20, 430),
                    (300 + sign * 140, 400), (300 + sign * 150, 300)]
            cv2.fillPoly(image, [np.array(ring, np.int32)], 1)
        measures, _ = gc.measure_from_photo("shorts", image.astype(bool))
        self.assertGreater(measures["hem"], 0.8 * measures["thigh"])
        self.assertEqual(measures["style"], "recto")


class MeasureTests(unittest.TestCase):
    def test_a_longer_garment_gives_longer_whole_centimetre_measures(self):
        for kind in ("tank", "shorts"):
            with self.subTest(kind=kind):
                usual = gc.STANDARD[kind]
                longer = {**usual, "length": round(usual["length"] * 1.15)}
                short_measures, _ = gc.measure_from_photo(kind, gc.silhouette(kind, usual, 600))
                long_measures, match = gc.measure_from_photo(kind, gc.silhouette(kind, longer, 600))
                self.assertGreater(match, 0.9)
                self.assertGreater(long_measures["length"], short_measures["length"] + 3)
                numbers = [v for k, v in long_measures.items() if k not in ("style", "profile")]
                self.assertTrue(all(isinstance(v, int) for v in numbers))

    def test_a_top_keeps_the_tested_block_and_takes_only_its_length_from_the_photo(self):
        usual = gc.STANDARD["tank"]
        odd = {**usual, "length": 80, "neck": 24, "shoulder": 40}
        measures, _ = gc.measure_from_photo("tank", gc.silhouette("tank", odd, 600))
        self.assertEqual(gc.mesh_measures("tank", measures), usual)
        self.assertGreater(measures["length"], round(usual["length"] * 52 / 50) + 2)
        self.assertEqual(measures["neck"], round(usual["neck"] * 52 / 50))
        self.assertIn("front", gc.length_edits("tank", measures))


if __name__ == "__main__":
    unittest.main()
