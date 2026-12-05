"""공개 배포 화면. 쓸 수 있는 곳이 임시 폴더뿐이라 기록이 오래 남지 않아요."""

import tempfile
from pathlib import Path

from app import render

render(
    Path(tempfile.gettempdir()) / "birdbook",
    notice="공개 데모예요. 등록한 사진과 기록은 누구나 보고 지울 수 있고, 언제든 사라져요. "
           "개인정보가 담긴 사진은 올리지 마세요. 사진은 4MB 이하만 올려 주세요.",
    inline_images=True,
)
