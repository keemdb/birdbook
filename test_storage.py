import tempfile
import unittest
from datetime import date
from pathlib import Path

from storage import Birdbook, group_by_species


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name) / "data"
        self.book = Birdbook(self.dir)

    def add(self, name="박새", latin="Parus minor", day=date(2026, 12, 1)):
        return self.book.add(b"jpeg", name, latin, True, day, "한강", "두 마리")

    def test_add_and_reload(self):
        self.add(day=date(2026, 11, 1))
        self.add("참새", "Passer montanus")
        newest, oldest = Birdbook(self.dir).all()
        self.assertEqual(newest.korean_name, "참새")
        self.assertEqual((oldest.korean_name, oldest.scientific_name, oldest.listed, oldest.seen_on,
                          oldest.place, oldest.memo), ("박새", "Parus minor", True, date(2026, 11, 1), "한강", "두 마리"))
        self.assertEqual(oldest.photo_path.read_bytes(), b"jpeg")

    def test_groups_same_species(self):
        self.add()
        self.add(latin="parus minor")
        self.assertEqual(len(group_by_species(self.book.all())), 1)
        self.add("모름새", "")
        self.add("모름새", "")
        self.assertEqual(len(group_by_species(self.book.all())), 2)

    def test_same_name_is_one_species_despite_scientific_name(self):
        self.add()
        self.add(latin="")
        self.add(latin="Parus major")
        self.add("Japanese Tit", "Parus minor")
        self.add("참새", "Passer montanus")
        self.assertEqual(sorted(len(group) for group in group_by_species(self.book.all())), [1, 4])

    def test_delete_removes_photo(self):
        sighting_id = self.add()
        photo = self.book.all()[0].photo_path
        self.book.delete(sighting_id)
        self.assertEqual(self.book.all(), [])
        self.assertFalse(photo.exists())

    def test_blank_name_writes_nothing(self):
        with self.assertRaises(ValueError):
            self.add("  ")
        self.assertEqual(list((self.dir / "photos").glob("*")), [])


if __name__ == "__main__":
    unittest.main()
