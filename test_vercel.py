import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

from app import new_job
from photos import prepare_photo
from storage import Birdbook


class VercelTests(unittest.TestCase):
    def test_public_screen_warns_that_records_are_shared_and_temporary(self):
        app = AppTest.from_file(str(Path(__file__).with_name("vercel_main.py")), default_timeout=30).run()
        self.assertFalse(app.exception)
        notice = " ".join(warning.value for warning in app.warning)
        self.assertIn("공개 데모", notice)
        self.assertIn("누구나", notice)

    def test_every_image_travels_with_the_page(self):
        # 서버가 여러 개라 /media 주소로 따로 받으면 다른 서버에 닿아 404가 나요.
        out = io.BytesIO()
        Image.new("RGB", (20, 20), "red").save(out, "JPEG")
        with tempfile.TemporaryDirectory() as folder, patch("tempfile.gettempdir", return_value=folder), \
                patch("app.uploaded_bytes", return_value=out.getvalue()), patch("app.digest", return_value="x"):
            Birdbook(Path(folder) / "birdbook").add(out.getvalue(), "참새", "", False, date(2026, 12, 5))
            app = AppTest.from_file(str(Path(__file__).with_name("vercel_main.py")), default_timeout=30)
            app.session_state["upload"] = "x"
            app.session_state["photo"] = prepare_photo(out.getvalue())
            app.session_state["job"] = {**new_job(), "tried": True}
            app.run()
        self.assertFalse(app.exception)
        urls = [image.url for element in app.get("image") for image in element.proto.imgs]
        self.assertEqual(len(urls), 3)  # 올린 사진, 홈, 도감
        for url in urls:
            self.assertTrue(url.startswith("data:image/jpeg;base64,"), url[:60])

    def test_sessions_start_when_the_home_folder_is_read_only(self):
        # Streamlit은 접속할 때 홈 폴더에 파일을 써요. Vercel의 홈 폴더에는 쓸 수 없어요.
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(Path(__file__).with_name("vercel_app.py"), folder)
            (Path(folder) / "vercel_main.py").write_text("")
            home = Path(folder) / "home"
            home.mkdir(mode=0o500)
            code = ("import sys; sys.path.insert(0, '.'); import vercel_app; "
                    "from streamlit.runtime.metrics_util import Installation; Installation.instance()")
            run = subprocess.run([sys.executable, "-c", code], cwd=folder, capture_output=True, text=True,
                                 env={**os.environ, "HOME": str(home)})
        self.assertEqual(run.returncode, 0, run.stderr[-300:])


if __name__ == "__main__":
    unittest.main()
