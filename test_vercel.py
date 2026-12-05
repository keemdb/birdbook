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


if __name__ == "__main__":
    unittest.main()
