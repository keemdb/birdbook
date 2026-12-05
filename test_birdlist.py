import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from birdlist import Bird, find_bird, load_birds, species_key
from convert_birdlist import convert

TIT = Bird("박새", "Parus minor", "Japanese Tit")
SPARROW = Bird("참새", "Passer montanus")
BIRDS = [TIT, SPARROW]
CSV = "korean_name,scientific_name,english_name\n박새,Parus minor,Japanese Tit\n참새,Passer montanus,\n"


class BirdListTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

    def test_matches_scientific_name_variants(self):
        for name in ("parus  minor", "Parus minor Temminck & Schlegel, 1848", "Parus minor minor"):
            self.assertEqual(find_bird(BIRDS, "", name), TIT)
        self.assertEqual(species_key(" Parus  Minor minor"), "parus minor")

    def test_falls_back_to_korean_name(self):
        self.assertEqual(find_bird(BIRDS, " 참새 ", "Passer unknown"), SPARROW)

    def test_unknown_is_none(self):
        self.assertIsNone(find_bird(BIRDS, "용", "Draco fictus"))
        self.assertIsNone(find_bird([Bird("무명", "")], "", ""))

    def test_reads_bom_and_cp949(self):
        for encoding in ("utf-8-sig", "cp949"):
            path = self.dir / f"{encoding}.csv"
            path.write_text(CSV, encoding=encoding)
            self.assertEqual(load_birds(path), BIRDS)

    def test_missing_file_and_missing_column(self):
        self.assertEqual(load_birds(self.dir / "none.csv"), [])
        path = self.dir / "bad.csv"
        path.write_text("name\n박새\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_birds(path)

    def test_subspecies_are_told_apart_by_name(self):
        great = Bird("중대백로", "Ardea alba")
        large = Bird("대백로", "Ardea alba alba")
        middle = Bird("중대백로", "Ardea alba modesta")
        birds = [great, large, middle]
        self.assertEqual(find_bird(birds, "대백로", "Ardea alba"), large)
        self.assertEqual(find_bird(birds, "중대백로", "Ardea alba modesta"), middle)
        self.assertEqual(find_bird(birds, "", "Ardea alba alba"), large)
        self.assertEqual(find_bird(birds, "Great Egret", "Ardea alba"), great)

    def test_convert_picks_a_sheet_and_keeps_subspecies(self):
        book = Workbook()
        book.active.title = "개요"
        sheet = book.create_sheet("조류")
        for row in [("대표국명", "학명"), (None, None), ("대백로", "Ardea alba alba"),
                    ("중대백로", "Ardea alba modesta")]:
            sheet.append(row)
        source = self.dir / "list.xlsx"
        book.save(source)
        target = self.dir / "birds_kr.csv"
        self.assertEqual(convert(source, target, "대표국명", "학명", sheet="조류"), 2)
        self.assertEqual([b.korean_name for b in load_birds(target)], ["대백로", "중대백로"])
        with self.assertRaisesRegex(ValueError, "개요"):
            convert(source, target, "대표국명", "학명", sheet="없는시트")

    def test_convert_csv_and_xlsx(self):
        rows = [("국명", "학명"), ("박새", "Parus minor"), ("박새", "Parus minor"),
                ("", ""), ("참새", "Passer montanus")]
        source_csv = self.dir / "in.csv"
        source_csv.write_text("".join(f"{a},{b}\n" for a, b in rows), encoding="cp949")
        book = Workbook()
        for row in rows:
            book.active.append(row)
        source_xlsx = self.dir / "in.xlsx"
        book.save(source_xlsx)

        for source in (source_csv, source_xlsx):
            target = self.dir / source.suffix[1:] / "birds_kr.csv"
            self.assertEqual(convert(source, target, "국명", "학명"), 2)
            self.assertEqual([b.korean_name for b in load_birds(target)], ["박새", "참새"])
            with self.assertRaisesRegex(ValueError, "국명"):
                convert(source, target, "이름", "학명")


if __name__ == "__main__":
    unittest.main()
