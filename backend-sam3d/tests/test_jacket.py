import io
import unittest

import numpy as np
import trimesh

from services.garment_creator import STANDARD, build_pieces, garment_glb
from services.photo_texture import find_zipper


def _jacket_photo():
    """A flat jacket: torso with a slightly tilted zipper and two sleeves."""
    mask = np.zeros((600, 900), bool)
    mask[80:560, 330:570] = True            # torso
    for y in range(110, 200):               # sleeves, apart from the torso below the armpits
        mask[y, 60:330] = True
        mask[y, 570:840] = True
    photo = np.full((600, 900, 3), 120, np.uint8)
    photo[mask] = (150, 90, 60)
    for y in range(80, 560):
        photo[y, 448 + (y - 80) // 80] = (240, 240, 240)  # teeth, a few pixels off the middle
    return photo, mask


class JacketTest(unittest.TestCase):
    def test_front_comes_in_two_halves(self):
        pieces = build_pieces("jacket", dict(STANDARD["jacket"]))
        self.assertTrue({"front_left", "front_right", "back"} <= set(pieces))
        self.assertNotIn("front", pieces)

    def test_glb_loads(self):
        scene = trimesh.load(io.BytesIO(garment_glb("jacket", dict(STANDARD["jacket"]))), file_type="glb", force="scene")
        self.assertGreater(sum(len(g.faces) for g in scene.geometry.values()), 100)

    def test_zipper_follows_the_middle_of_the_torso(self):
        photo, mask = _jacket_photo()
        top, bottom = find_zipper(photo, mask)
        self.assertLess(top[1], 120)
        self.assertGreater(bottom[1], 520)
        self.assertAlmostEqual(top[0], 448, delta=8)
        self.assertAlmostEqual(bottom[0], 454, delta=8)

    def test_no_zipper_in_tiny_cutout(self):
        self.assertIsNone(find_zipper(np.zeros((40, 40, 3), np.uint8), np.ones((40, 40), bool)))


class PuffTests(unittest.TestCase):
    @staticmethod
    def jacket_mask(middle, hem):
        """Body (hem ... middle wide) under a wide yoke with sleeves."""
        mask = np.zeros((600, 800), bool)
        mask[100:250, 150:650] = True  # shoulders and sleeves
        for row in range(250, 550):
            share = (row - 250) / 300
            half = (middle + (hem - middle) * share ** 3) / 2
            mask[row, int(400 - half) : int(400 + half)] = True
        return mask

    def test_a_balloon_body_puffs_more_than_a_straight_one(self):
        from services.jacket_shape import puff_from_photo

        straight = puff_from_photo(self.jacket_mask(300, 300))
        balloon = puff_from_photo(self.jacket_mask(360, 290))
        self.assertLess(straight, 0.1)
        self.assertGreater(balloon, 0.9)

    def test_the_pieces_are_cut_roomy_but_hem_armholes_and_cuffs_are_not(self):
        from services.patterns.analyzer import from_scene
        from services.patterns.segmenter import segment
        from services.patterns.sewing import _sleeve_frame, _vertices_of, add_volume
        from services.garment_pipeline import read_garment_scene

        mesh = from_scene(read_garment_scene(garment_glb("longsleeve", STANDARD["jacket"]), "j.glb")[0])
        pieces = segment(mesh)
        rest = mesh.vertices.copy()
        roomy = add_volume(rest, mesh, pieces, {"torso": 0.15, "sleeve": 0.1, "cuff": 0.75})
        torso = _vertices_of(mesh, pieces, ("front", "back"))
        y = rest[torso, 1]
        share = (y - y.min()) / np.ptp(y)
        middle = rest[torso].mean(0)
        def girth(points):
            return np.linalg.norm((points - middle)[:, [0, 2]], axis=1)
        grown = girth(roomy[torso]) / np.maximum(girth(rest[torso]), 1e-9)
        self.assertGreater(np.median(grown[np.abs(share - 0.3) < 0.05]), 1.12)
        self.assertLess(np.max(np.abs(grown[share < 0.02] - 1)), 0.01)  # hem band
        self.assertLess(np.max(np.abs(grown[share > 0.6] - 1)), 0.01)  # armholes, neck
        sleeve = _vertices_of(mesh, pieces, ("sleeve_left",))
        along, radial, length = _sleeve_frame(rest, mesh, sleeve, torso)
        new_radial = _sleeve_frame(roomy, mesh, sleeve, torso)[1]
        ratio = np.linalg.norm(new_radial, axis=1) / np.maximum(np.linalg.norm(radial, axis=1), 1e-9)
        t = along / length
        self.assertGreater(np.median(ratio[np.abs(t - 0.45) < 0.05]), 1.08)
        self.assertLess(np.median(ratio[t > 0.98]), 0.8)

    def test_a_tight_cuff_in_the_photo_narrows_the_cut(self):
        from services.jacket_shape import jacket_volume

        self.assertEqual(jacket_volume(0.0, 1.0)["cuff"], 1.0)
        self.assertLess(jacket_volume(0.0, 0.5)["cuff"], 0.8)
        self.assertGreater(jacket_volume(1.0, 1.0)["torso"], jacket_volume(0.0, 1.0)["torso"])


    def test_the_neckline_of_an_open_jacket_comes_in_to_the_neck_and_up_at_the_back(self):
        from services.garment_from_photos import _arrays
        from services.jacket_shape import hug_neck
        from services.patterns.analyzer import boundary_edges, weld_ids

        vertices, faces, _ = _arrays(garment_glb("longsleeve", STANDARD["jacket"]))
        top = vertices[:, 1].max()
        neck = trimesh.creation.cylinder(radius=0.05, height=0.2, sections=48).subdivide_to_size(0.005)
        neck.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        neck.apply_translation((0, top + 0.05, 0))
        shaped = hug_neck(vertices, vertices, faces, neck, {"neck": np.array([0.0, top, 0.0])})
        weld = weld_ids(vertices)
        edge = np.unique(boundary_edges(weld[faces]))
        ring = np.flatnonzero(np.isin(weld, edge) & (vertices[:, 1] > top - 0.05) & (np.abs(vertices[:, 0]) < 0.12))
        before = np.linalg.norm(vertices[ring][:, [0, 2]], axis=1)
        after = np.linalg.norm(shaped[ring][:, [0, 2]], axis=1)
        self.assertLess(after.mean(), before.mean() - 0.01)
        self.assertLess(after.max(), 0.05 + 0.03)
        back = ring[vertices[ring, 2] < -0.02]
        self.assertGreater((shaped[back, 1] - vertices[back, 1]).mean(), 0.01)


if __name__ == "__main__":
    unittest.main()


class HangFrontTests(unittest.TestCase):
    def test_front_falls_from_the_chest(self):
        from services.jacket_shape import HANG_TAPER, hang_front

        # A column of the front: forward at the chest (y=1.3), clinging back below it.
        ys = np.linspace(1.0, 1.4, 21)
        zs = np.where(ys > 1.3, 0.12, 0.05)
        points = np.stack([np.zeros_like(ys), ys, zs], 1)
        hung = hang_front(points, {"neck": [0.0, 1.5, 0.0]})
        below = ys < 1.3
        expected = 0.12 - HANG_TAPER * (1.32 - ys[below])
        np.testing.assert_allclose(hung[below, 2], np.maximum(zs[below], expected), atol=1e-9)
        np.testing.assert_array_equal(hung[~below], points[~below])


class SmoothCutTests(unittest.TestCase):
    def test_a_slanted_cut_through_triangles_comes_out_straighter(self):
        from services.garment_from_photos import _smooth_cut

        rng = np.random.default_rng(0)
        grid = np.array([[x, y, 0.0] for y in range(21) for x in range(21)], float)
        grid[:, :2] += rng.uniform(-0.2, 0.2, (len(grid), 2))  # an uneven mesh, like the patterns
        faces = []
        for y in range(20):
            for x in range(20):
                a = y * 21 + x
                faces += [[a, a + 1, a + 22], [a, a + 22, a + 21]]
        faces = np.array(faces)
        centres = grid[faces].mean(1)
        kept = centres[:, 0] > 5 + 0.5 * centres[:, 1]  # cut along x = 5 + y / 2
        used = np.unique(faces[kept])
        edge = used[np.isin(used, faces[~kept])]
        edge = edge[(grid[edge, 1] > 1) & (grid[edge, 1] < 19)]

        def off(points):
            return np.abs(points[edge, 0] - (5 + 0.5 * points[edge, 1])).mean()

        smoothed = _smooth_cut(grid, grid, faces, kept)
        self.assertLess(off(smoothed), 0.6 * off(grid))
        away = ~np.isin(np.arange(len(grid)), faces[~kept]) | ~np.isin(np.arange(len(grid)), faces[kept])
        self.assertTrue(np.allclose(smoothed[away], grid[away]))  # only the cut's edge moves


class BlazerShapeTests(unittest.TestCase):
    def test_the_body_falls_straight_past_the_small_of_the_back(self):
        from services.jacket_shape import DRAPE_TAPER, drape

        # A ring of points at each height: wide at the shoulder blades, pinched below.
        angles = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        radii = {1.4: 0.18, 1.2: 0.12, 1.0: 0.17}
        final = np.array([[r * np.cos(a), y, r * np.sin(a)] for y, r in radii.items() for a in angles])
        rest = final.copy()
        draped = drape(final, rest, {"neck": np.array([0.0, 1.6, 0.0])}, 0.0)
        radius = np.linalg.norm(draped[:, [0, 2]], axis=1).reshape(3, -1)
        self.assertTrue(np.allclose(radius[1], 0.18 - DRAPE_TAPER * 0.2, atol=1e-6))  # bridged, not pinched
        self.assertTrue(np.allclose(radius[0], 0.18))  # the top stays
        self.assertTrue(np.allclose(draped[:, 1], final[:, 1]))  # nothing moves up or down

    def test_the_fronts_meet_below_the_button_and_the_lapels_stay_open(self):
        from services.jacket_shape import close_front

        rest = np.array([[x, y, 0.1] for y in (0.1, 0.3, 0.6) for x in (-0.15, -0.05, 0.05, 0.15)])
        edge = np.isin(np.round(np.abs(rest[:, 0]), 3), [0.05])
        final = rest.copy()
        closed = close_front(final, rest, edge, 0.0, 0.35, 0.0)
        self.assertTrue(np.allclose(closed[(rest[:, 1] < 0.35) & edge, 0], 0.0))  # the edges meet
        self.assertTrue(np.allclose(closed[rest[:, 1] > 0.5], final[rest[:, 1] > 0.5]))  # the lapels
        self.assertTrue((np.abs(closed[:, 0]) <= np.abs(final[:, 0]) + 1e-9).all())
