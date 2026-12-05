"""내 도감: 기록은 SQLite에, 사진은 photos 폴더에 저장해요."""

import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from birdlist import species_key


@dataclass(frozen=True)
class Sighting:
    id: int
    korean_name: str
    scientific_name: str
    listed: bool
    seen_on: date
    place: str
    memo: str
    photo_path: Path
    created_at: str


class Birdbook:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        (self.data_dir / "photos").mkdir(parents=True, exist_ok=True)
        self._run(
            "CREATE TABLE IF NOT EXISTS sightings (id INTEGER PRIMARY KEY, korean_name TEXT, "
            "scientific_name TEXT, listed INTEGER, seen_on TEXT, place TEXT, memo TEXT, "
            "photo TEXT, created_at TEXT)"
        )

    def _run(self, sql, values=()):
        with closing(sqlite3.connect(self.data_dir / "birdbook.db")) as db:
            with db:
                cursor = db.execute(sql, values)
                return cursor.fetchall(), cursor.lastrowid

    def add(self, jpeg: bytes, korean_name: str, scientific_name: str, listed: bool,
            seen_on: date, place: str = "", memo: str = "") -> int:
        if not korean_name.strip():
            raise ValueError("새 이름을 입력해 주세요.")
        relative = f"photos/{uuid.uuid4().hex}.jpg"
        path = self.data_dir / relative
        path.write_bytes(jpeg)
        try:
            _, row_id = self._run(
                "INSERT INTO sightings (korean_name, scientific_name, listed, seen_on, place, memo, "
                "photo, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (korean_name.strip(), scientific_name.strip(), int(listed), seen_on.isoformat(),
                 place.strip(), memo.strip(), relative, datetime.now().isoformat(timespec="seconds")),
            )
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return row_id

    def all(self) -> list[Sighting]:
        rows, _ = self._run(
            "SELECT id, korean_name, scientific_name, listed, seen_on, place, memo, photo, created_at "
            "FROM sightings ORDER BY seen_on DESC, id DESC"
        )
        return [Sighting(row[0], row[1], row[2], bool(row[3]), date.fromisoformat(row[4]),
                         row[5], row[6], self.data_dir / row[7], row[8]) for row in rows]

    def delete(self, sighting_id: int) -> None:
        rows, _ = self._run("SELECT photo FROM sightings WHERE id = ?", (sighting_id,))
        self._run("DELETE FROM sightings WHERE id = ?", (sighting_id,))
        for (photo,) in rows:
            (self.data_dir / photo).unlink(missing_ok=True)


def group_by_species(sightings: list[Sighting]) -> list[list[Sighting]]:
    """학명이나 국명 중 하나라도 같으면 같은 종으로 묶어요."""
    groups: list[tuple[set, list[Sighting]]] = []
    for sighting in sightings:
        keys = {("국명", "".join(sighting.korean_name.split()))}
        latin = species_key(sighting.scientific_name)
        if latin:
            keys.add(("학명", latin))
        members = [sighting]
        for group in [group for group in groups if group[0] & keys]:
            groups.remove(group)
            keys |= group[0]
            members = group[1] + members
        groups.append((keys, members))
    order = {sighting.id: index for index, sighting in enumerate(sightings)}
    result = [sorted(members, key=lambda s: order[s.id]) for _, members in groups]
    return sorted(result, key=lambda members: order[members[0].id])
