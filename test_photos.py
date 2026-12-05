import io
import unittest
from datetime import date

from PIL import Image

from photos import PhotoError, prepare_photo


def make(size=(40, 20), fmt="JPEG", mode="RGB", taken=None, orientation=None, gps=False):
    image = Image.new(mode, size, "red")
    exif = Image.Exif()
    if taken:
        exif.get_ifd(0x8769)[0x9003] = taken
    if orientation:
        exif[0x0112] = orientation
    if gps:
        exif.get_ifd(0x8825)[1] = "N"
    out = io.BytesIO()
    image.save(out, fmt, **({"exif": exif} if taken or orientation or gps else {}))
    return out.getvalue()


def opened(photo):
    return Image.open(io.BytesIO(photo.jpeg))


class PhotoTests(unittest.TestCase):
    def test_removes_exif_and_keeps_date(self):
        photo = prepare_photo(make(taken="2026:11:30 08:15:00", gps=True))
        self.assertEqual(photo.taken_on, date(2026, 11, 30))
        self.assertEqual(dict(opened(photo).getexif()), {})

    def test_applies_orientation(self):
        self.assertEqual(opened(prepare_photo(make(orientation=6))).size, (20, 40))

    def test_shrinks_large_png_with_alpha(self):
        result = opened(prepare_photo(make((4000, 2000), "PNG", "RGBA")))
        self.assertEqual((result.format, result.size), ("JPEG", (1568, 784)))

    def test_rejects_broken_and_unsupported(self):
        for raw in (b"not an image", make(fmt="GIF"), make()[:100]):
            with self.assertRaises(PhotoError):
                prepare_photo(raw)

    def test_bad_exif_date_is_none(self):
        self.assertIsNone(prepare_photo(make(taken="0000:00:00 00:00:00")).taken_on)


if __name__ == "__main__":
    unittest.main()
