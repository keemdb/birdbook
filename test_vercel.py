import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


class VercelTests(unittest.TestCase):
    def test_public_screen_warns_that_records_are_shared_and_temporary(self):
        app = AppTest.from_file(str(Path(__file__).with_name("vercel_main.py")), default_timeout=30).run()
        self.assertFalse(app.exception)
        notice = " ".join(warning.value for warning in app.warning)
        self.assertIn("공개 데모", notice)
        self.assertIn("누구나", notice)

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
