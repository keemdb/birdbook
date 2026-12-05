"""업로드한 사진을 위치 정보 없는 JPEG로 바꿔요."""

import io
from dataclasses import dataclass
from datetime import date, datetime

from PIL import Image, ImageOps


class PhotoError(Exception):
    """화면에 보여 줄 사진 오류."""


@dataclass(frozen=True)
class Photo:
    jpeg: bytes
    taken_on: date | None


def _taken_on(image):
    try:
        exif = image.getexif()
        value = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
        return datetime.strptime(str(value)[:10], "%Y:%m:%d").date()
    except Exception:  # 날짜는 없어도 되는 값이라 깨진 EXIF는 무시해요.
        return None


def prepare_photo(raw: bytes, max_side: int = 1568) -> Photo:
    try:
        image = Image.open(io.BytesIO(raw))
        if image.format not in ("JPEG", "PNG", "MPO"):  # MPO는 휴대폰의 여러 장짜리 JPEG
            raise PhotoError("JPG 또는 PNG 사진만 올릴 수 있어요.")
        image.load()
        taken_on = _taken_on(image)
        upright = ImageOps.exif_transpose(image).convert("RGB")
        upright.thumbnail((max_side, max_side))
        # 새 이미지에 픽셀만 옮겨 EXIF, XMP 같은 부가 정보를 남기지 않아요.
        clean = Image.new("RGB", upright.size)
        clean.paste(upright)
        out = io.BytesIO()
        clean.save(out, "JPEG", quality=90)
    except PhotoError:
        raise
    except Exception:
        raise PhotoError("사진을 읽지 못했어요. 파일이 손상되지 않았는지 확인해 주세요.") from None
    return Photo(out.getvalue(), taken_on)
