import json
import unittest
from unittest.mock import patch

from anthropic import AnthropicError
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from birdlist import Bird
from graph import IdentifyError, identify_bird, live_model, run_summary

BIRDS = [Bird("박새", "Parus minor")]


def candidate(name="Great tit", latin="Parus minor Temminck", confidence="높음"):
    return {"korean_name": name, "scientific_name": latin, "confidence": confidence,
            "features": "검은 머리", "caution": "쇠박새"}


def answer(*candidates):
    return json.dumps({"candidates": list(candidates)}, ensure_ascii=False)


def fake_model(*responses):
    pending, calls = iter(responses), []

    def invoke(messages):
        calls.append(messages)
        response = next(pending)
        if isinstance(response, Exception):
            raise response
        return AIMessage(content=response)

    return RunnableLambda(invoke), calls


class GraphTests(unittest.TestCase):
    def test_not_a_bird_stops_after_one_call(self):
        model, calls = fake_model("no")
        result = identify_bird(b"jpg", BIRDS, model=model)
        self.assertIs(result["is_bird"], False)
        self.assertEqual((len(calls), result["steps"]), (1, ["check_photo"]))

    def test_identifies_and_matches(self):
        model, _ = fake_model("yes", "```json\n" + answer(candidate(), candidate("용", "Draco fictus", "낮음")) + "\n```")
        result = identify_bird(b"jpg", BIRDS, model=model)
        first, second = result["candidates"]
        self.assertEqual((first["korean_name"], first["scientific_name"], first["listed"]), ("박새", "Parus minor", True))
        self.assertEqual((second["korean_name"], second["listed"]), ("용", False))
        self.assertEqual(result["steps"], ["check_photo", "identify", "match_list"])
        self.assertEqual(run_summary(result), "START → check_photo → identify → match_list → END · 모델 호출 2회")

    def test_image_is_sent_both_times(self):
        model, calls = fake_model("yes", answer(candidate()))
        identify_bird(b"jpg", BIRDS, model=model)
        self.assertEqual(len(calls), 2)
        for messages in calls:
            blocks = [block for block in messages[-1].content if block["type"] == "image"]
            self.assertEqual(blocks[0]["mime_type"], "image/jpeg")

    def test_bad_responses_set_error(self):
        missing = candidate()
        del missing["features"]
        cases = [["maybe"], ["yes", answer(candidate())[:-1]], ["yes", answer()],
                 ["yes", answer(*[candidate()] * 4)], ["yes", answer(candidate(confidence="확실"))],
                 ["yes", answer(missing)], ["yes", "[]"]]
        for responses in cases:
            with self.subTest(responses=responses):
                model, _ = fake_model(*responses)
                result = identify_bird(b"jpg", BIRDS, model=model)
                self.assertIn("error", result)
                self.assertNotIn("candidates", result)

    def test_conflicting_names_need_checking(self):
        birds = [Bird("박새", "Parus minor"), Bird("쇠박새", "Poecile palustris")]
        model, _ = fake_model("yes", answer(candidate("쇠박새", "Parus minor")))
        item = identify_bird(b"jpg", birds, model=model)["candidates"][0]
        self.assertEqual((item["korean_name"], item["scientific_name"], item["listed"]),
                         ("쇠박새", "Parus minor", False))

    def test_subspecies_name_is_listed_not_flagged(self):
        birds = [Bird("중대백로", "Ardea alba"), Bird("대백로", "Ardea alba alba")]
        model, _ = fake_model("yes", answer(candidate("대백로", "Ardea alba")))
        item = identify_bird(b"jpg", birds, model=model)["candidates"][0]
        self.assertEqual((item["korean_name"], item["listed"]), ("대백로", True))

    def test_cut_off_and_refused_replies_say_so(self):
        for reason, word in (("max_tokens", "잘렸"), ("refusal", "거절")):
            model = RunnableLambda(lambda _: AIMessage(content="", response_metadata={"stop_reason": reason}))
            self.assertIn(word, identify_bird(b"jpg", BIRDS, model=model)["error"])

    def test_live_model_leaves_room_for_thinking(self):
        with patch("graph.os.getenv", return_value="test-key"):
            model = live_model()
        self.assertEqual((model.max_tokens, model.default_request_timeout), (16000, 120))

    def test_api_error_sets_error(self):
        model, _ = fake_model(AnthropicError("boom"))
        self.assertIn("error", identify_bird(b"jpg", BIRDS, model=model))

    def test_missing_key(self):
        with patch("graph.os.getenv", return_value=""), patch("graph.dotenv_values", return_value={}):
            with self.assertRaises(IdentifyError):
                identify_bird(b"jpg", BIRDS)


if __name__ == "__main__":
    unittest.main()
