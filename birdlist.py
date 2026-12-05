"""한국 새 목록을 읽고 판별 후보의 이름을 대조해요."""

import csv
import io
from dataclasses import dataclass
from pathlib import Path

COLUMNS = ("korean_name", "scientific_name", "english_name")


@dataclass(frozen=True)
class Bird:
    korean_name: str
    scientific_name: str
    english_name: str = ""


def read_text(path: Path) -> str:
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            return data.decode("cp949")  # 한글 Excel의 기본 CSV
        except UnicodeDecodeError:
            raise ValueError("CSV는 UTF-8 또는 CP949로 저장해 주세요.") from None


def load_birds(path: Path) -> list[Bird]:
    if not path.exists():
        return []
    reader = csv.DictReader(io.StringIO(read_text(path)))
    if not set(COLUMNS[:2]) <= set(reader.fieldnames or []):
        raise ValueError(f"새 목록에는 {', '.join(COLUMNS[:2])} 열이 필요해요.")
    birds = [Bird(*((row.get(column) or "").strip() for column in COLUMNS)) for row in reader]
    return [bird for bird in birds if bird.korean_name]


def species_key(scientific_name: str) -> str:
    """명명자와 아종을 뺀 '속명 종소명'."""
    return " ".join(scientific_name.lower().split()[:2])


def find_bird(birds: list[Bird], korean_name: str, scientific_name: str) -> Bird | None:
    name = korean_name.strip()
    key = species_key(scientific_name)
    if key:
        same = [bird for bird in birds if species_key(bird.scientific_name) == key]
        full = " ".join(scientific_name.lower().split())
        # 아종이 여러 줄이면 학명 전체, 국명 순서로 좁혀요.
        exact = [bird for bird in same if " ".join(bird.scientific_name.lower().split()) == full]
        for matches in ([b for b in exact if b.korean_name == name], [b for b in same if b.korean_name == name],
                        exact, same):
            if matches:
                return matches[0]
    if name:
        for bird in birds:
            if bird.korean_name == name:
                return bird
    return None
