import io
import tempfile
import threading
import time
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

from graph import IdentifyError
from app import handle_upload, identify_once, new_job, register, remember_upload
from storage import Birdbook

RESULT = {"is_bird": True, "steps": ["check_photo", "identify", "match_list"], "candidates": [
    {"korean_name": "박새", "scientific_name": "Parus minor", "confidence": "높음",
     "features": "검은 머리", "caution": "쇠박새", "listed": True}]}


def jpeg(color):
    out = io.BytesIO()
    Image.new("RGB", (20, 20), color).save(out, "JPEG")
    return out.getvalue()


def screen(data_dir):
    from pathlib import Path

    from app import render

    render(Path(data_dir))


class AppTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        # 따로 가짜를 넣지 않은 테스트가 실제 API를 부르지 않게 막아요.
        guard = patch("graph.live_model", side_effect=AssertionError("테스트에서 실제 API 호출"))
        guard.start()
        self.addCleanup(guard.stop)

    def save(self, book, state):
        return register(book, state, "박새", "Parus minor", True, date(2026, 12, 5), "", "")

    def test_new_photo_clears_previous_result(self):
        state = {}
        handle_upload(jpeg("red"), state)
        state["job"]["result"] = RESULT
        handle_upload(jpeg("red"), state)
        self.assertEqual(state["job"]["result"], RESULT)
        handle_upload(jpeg("blue"), state)
        self.assertIsNone(state["job"]["result"])
        handle_upload(b"broken", state)
        self.assertNotIn("photo", state)
        self.assertIn("upload_error", state)

    def test_register_twice_saves_once(self):
        book, state = Birdbook(self.dir), {}
        handle_upload(jpeg("red"), state)
        self.assertIsNotNone(self.save(book, state))
        self.assertIsNone(self.save(book, state))
        handle_upload(jpeg("red"), state)
        self.assertIsNone(self.save(book, state))
        self.assertEqual(len(book.all()), 1)

    def test_nothing_saved_before_register(self):
        # 판별 결과가 화면에 떠도 등록 버튼 전에는 저장하지 않아요.
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30)
        app.session_state["upload"] = "x"
        app.session_state["photo"] = prepared()
        app.session_state["job"] = {**new_job(), "tried": True, "result": RESULT}
        with patch("app.uploaded_bytes", return_value=jpeg("red")), patch("app.digest", return_value="x"):
            app.run()
            self.assertFalse(app.exception)
            self.assertEqual(Birdbook(self.dir).all(), [])
            next(b for b in app.button if b.label == "도감에 등록").click().run()
        self.assertFalse(app.exception)
        self.assertEqual([s.korean_name for s in Birdbook(self.dir).all()], ["박새"])

    def test_double_click_identifies_once(self):
        job, calls = new_job(), []

        def run():
            calls.append(1)
            time.sleep(0.3)
            return RESULT

        threads = [threading.Thread(target=identify_once, args=(job, run)) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual((len(calls), job["result"]), (1, RESULT))
        identify_once(job, run)  # 끝난 뒤 다시 누르면 새로 판별해요.
        self.assertEqual(len(calls), 2)

    def test_simultaneous_register_saves_once(self):
        book, state = Birdbook(self.dir), {}
        handle_upload(jpeg("red"), state)
        add = book.add

        def slow_add(*args):
            time.sleep(0.3)
            return add(*args)

        book.add = slow_add
        threads = [threading.Thread(target=self.save, args=(book, state)) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(book.all()), 1)

    def test_identifying_again_resets_the_choice(self):
        second = {**RESULT["candidates"][0], "korean_name": "쇠박새"}
        third = {**second, "korean_name": "멧새"}
        results = [{**RESULT, "candidates": [RESULT["candidates"][0], second]},
                   {**RESULT, "candidates": [RESULT["candidates"][0], third]}]
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30)
        app.session_state["upload"] = "x"
        app.session_state["photo"] = prepared()
        app.session_state["job"] = new_job()
        with patch("app.uploaded_bytes", return_value=jpeg("red")), patch("app.digest", return_value="x"), \
                patch("app.identify_bird", side_effect=results):
            app.run()
            app.run()  # 첫 판별은 자동
            app.radio[0].set_value(1).run()
            next(b for b in app.button if b.label == "다시 판별").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.radio[0].value, 0)

    def test_prompt_photo_stays_until_replaced(self):
        def sent(*contents, typed=""):
            files = [SimpleNamespace(getvalue=lambda data=data: data) for data in contents]
            return SimpleNamespace(files=files, text=typed)

        state = {}
        self.assertIsNone(remember_upload(None, state))
        self.assertEqual(remember_upload(sent(b"first"), state), b"first")
        self.assertEqual(remember_upload(None, state), b"first")  # 다른 버튼을 눌러도 유지
        self.assertEqual(remember_upload(sent(typed="이 새 뭐야?"), state), b"first")
        self.assertEqual(remember_upload(sent(b"second"), state), b"second")

    def test_screen_has_a_prompt_that_takes_images(self):
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.chat_input), 1)

    def test_has_home_birdbook_and_write_menus(self):
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30).run()
        self.assertEqual([tab.label.split()[-1] for tab in app.tabs], ["홈", "도감", "작성"])

    def test_home_feed_shows_each_record_and_birdbook_counts_species(self):
        book = Birdbook(self.dir)
        book.add(jpeg("red"), "박새", "Parus minor", True, date(2026, 12, 4), "한강", "두 마리")
        book.add(jpeg("blue"), "박새", "Parus minor", True, date(2026, 12, 5))
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30).run()
        self.assertFalse(app.exception)
        home, species, _ = app.tabs
        self.assertEqual([b.label for b in home.button], ["삭제", "삭제"])
        self.assertIn("두 마리", [t.value for t in home.text])
        self.assertEqual([e.label for e in species.expander], ["박새 2건"])

    def open_with_photo(self):
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30)
        app.session_state["upload"] = "x"
        app.session_state["photo"] = prepared()
        app.session_state["job"] = new_job()
        return app

    def test_new_photo_is_identified_without_a_click_and_only_once(self):
        app = self.open_with_photo()
        with patch("app.uploaded_bytes", return_value=jpeg("red")), patch("app.digest", return_value="x"), \
                patch("app.identify_bird", return_value=RESULT) as identify:
            app.run()
            app.run()
        self.assertFalse(app.exception)
        self.assertEqual(identify.call_count, 1)
        self.assertEqual([s.value for s in app.subheader], ["박새"])
        self.assertEqual(Birdbook(self.dir).all(), [])

    def test_failed_identification_waits_for_a_click_to_retry(self):
        app = self.open_with_photo()
        with patch("app.uploaded_bytes", return_value=jpeg("red")), patch("app.digest", return_value="x"), \
                patch("app.identify_bird", side_effect=[IdentifyError("키가 없어요"), RESULT]) as identify:
            app.run()
            app.run()
            self.assertEqual(identify.call_count, 1)
            self.assertEqual([e.value for e in app.error], ["키가 없어요"])
            next(b for b in app.button if b.label == "다시 판별").click().run()
        self.assertEqual((identify.call_count, len(app.error)), (2, 0))
        self.assertEqual([s.value for s in app.subheader], ["박새"])

    def test_missing_list_shows_guide(self):
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("convert_birdlist.py" in warning.value for warning in app.warning))

    def test_delete_from_birdbook(self):
        Birdbook(self.dir).add(jpeg("red"), "참새", "", False, date(2026, 12, 5))
        app = AppTest.from_function(screen, args=(str(self.dir),), default_timeout=30).run()
        next(b for b in app.button if b.label == "삭제").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(Birdbook(self.dir).all(), [])


def prepared():
    from photos import prepare_photo

    return prepare_photo(jpeg("red"))


if __name__ == "__main__":
    unittest.main()
