import io
import unittest

import numpy as np
from PIL import Image

from services import green_backdrop


def _png(rgba: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buffer, "PNG")
    return buffer.getvalue()


@unittest.skipUnless(green_backdrop.model_path().is_file(), "falta el modelo de recorte (ISNet)")
class WhiteThumbnailTest(unittest.TestCase):
    def photo_without_background(self):
        rgba = np.zeros((400, 300, 4), np.uint8)  # fondo transparente (con color debajo: no debe verse)
        rgba[..., :3] = (10, 200, 10)
        rgba[100:300, 80:220] = (180, 30, 30, 255)  # la prenda
        return _png(rgba)

    def test_the_garment_goes_on_white_and_fits_the_thumbnail(self):
        jpeg = green_backdrop.white_thumbnail(self.photo_without_background())
        picture = np.array(Image.open(io.BytesIO(jpeg)).convert("RGB"))
        self.assertLessEqual(max(picture.shape[:2]), green_backdrop.THUMB_SIDE)
        self.assertEqual(picture.shape[0], picture.shape[1])  # cuadrada: la tarjeta no recorta el zapato
        self.assertTrue((picture[:3, :3] > 245).all())  # las esquinas son blancas
        centre = picture[picture.shape[0] // 2, picture.shape[1] // 2]
        self.assertGreater(int(centre[0]), 140)  # la prenda conserva su color (rojo)
        self.assertLess(int(centre[1]), 80)

    def test_shoes_use_their_own_cutout_rule(self):
        self.assertIsNotNone(green_backdrop.white_thumbnail(self.photo_without_background(), shoes=True))

    def test_unreadable_photo_gives_none(self):
        self.assertIsNone(green_backdrop.white_thumbnail(b"no es una imagen"))


if __name__ == "__main__":
    unittest.main()
