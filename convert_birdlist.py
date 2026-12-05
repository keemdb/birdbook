"""내려받은 목록(CSV/XLSX)을 앱이 읽는 data/birds_kr.csv로 바꿔요."""

import argparse
import csv
import io
from pathlib import Path

from openpyxl import load_workbook

from birdlist import COLUMNS, read_text


def _rows(source: Path, sheet: str | None):
    if source.suffix.lower() == ".xlsx":
        book = load_workbook(source, read_only=True, data_only=True)
        try:
            if sheet and sheet not in book.sheetnames:
                raise ValueError(f"'{sheet}' 시트가 없어요. 있는 시트: {book.sheetnames}")
            return [["" if value is None else str(value) for value in row]
                    for row in (book[sheet] if sheet else book.active).iter_rows(values_only=True)]
        finally:
            book.close()
    if source.suffix.lower() == ".csv":
        return list(csv.reader(io.StringIO(read_text(source))))
    raise ValueError("CSV 또는 XLSX 파일만 바꿀 수 있어요.")


def convert(source: Path, target: Path, korean: str, scientific: str, english: str | None = None,
            sheet: str | None = None) -> int:
    rows = _rows(source, sheet)
    header = [value.strip() for value in rows[0]] if rows else []
    wanted = [korean, scientific, *([english] if english else [])]
    missing = [name for name in wanted if name not in header]
    if missing:
        raise ValueError(f"열 {missing}이(가) 없어요. 첫 줄의 열 이름: {header}")

    def cell(row, name):
        index = header.index(name) if name else len(row)
        return row[index].strip() if index < len(row) else ""

    birds = {}
    for row in rows[1:]:
        name, latin = cell(row, korean), cell(row, scientific)
        if name and latin:
            birds.setdefault((name, " ".join(latin.lower().split())), (name, latin, cell(row, english)))  # 아종도 남겨요
    if not birds:
        raise ValueError("바꿀 새가 한 줄도 없어요. 첫 시트와 열 이름을 확인해 주세요.")

    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(birds.values())
    return len(birds)


def main():
    parser = argparse.ArgumentParser(description="새 목록을 data/birds_kr.csv로 바꿔요. 조류 행만 남겨서 넣으세요.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--korean", required=True, help="국명 열 이름")
    parser.add_argument("--scientific", required=True, help="학명 열 이름")
    parser.add_argument("--english", help="영명 열 이름")
    parser.add_argument("--sheet", help="XLSX에서 읽을 시트 이름 (없으면 첫 화면의 시트)")
    args = parser.parse_args()
    target = Path(__file__).with_name("data") / "birds_kr.csv"
    try:
        count = convert(args.source, target, args.korean, args.scientific, args.english, args.sheet)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{count}개 이름을 {target}에 저장했어요.")


if __name__ == "__main__":
    main()
