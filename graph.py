"""사진 속 새를 판별하는 LangGraph: check_photo → identify → match_list."""

import base64
import json
import os
from pathlib import Path
from typing import TypedDict

from anthropic import AnthropicError
from dotenv import dotenv_values
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from birdlist import Bird, find_bird, species_key

CONFIDENCE = ("높음", "보통", "낮음")
FIELDS = ("korean_name", "scientific_name", "confidence", "features", "caution")


class Candidate(TypedDict):
    korean_name: str
    scientific_name: str
    confidence: str
    features: str
    caution: str
    listed: bool


class State(TypedDict, total=False):
    image: str
    is_bird: bool
    candidates: list[Candidate]
    steps: list[str]
    error: str


class IdentifyError(Exception):
    """화면에 보여 줄 판별 오류."""


def live_model():
    key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not key:
        env = dotenv_values(Path(__file__).with_name(".env"))
        key = (env.get("ANTHROPIC_API_KEY") or "").strip()
    if not key:
        raise IdentifyError("Claude API 키가 없어요. birdbook 폴더의 .env에 ANTHROPIC_API_KEY를 설정해 주세요.")
    return ChatAnthropic(
        model="claude-sonnet-5-5", api_key=key, base_url="https://api.anthropic.com",
        max_tokens=16000, max_retries=0, timeout=120,  # 생각 토큰도 max_tokens에 포함돼요.
    )


def parse_candidates(text: str) -> list[dict]:
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        data = json.loads(text)
    except ValueError:
        raise IdentifyError("모델 응답에 JSON 문법 오류가 있어요. 다시 판별해 주세요.") from None
    candidates = data.get("candidates") if isinstance(data, dict) else None
    valid = (
        isinstance(candidates, list)
        and 1 <= len(candidates) <= 3
        and all(
            isinstance(item, dict)
            and all(isinstance(item.get(field), str) for field in FIELDS)
            and item["korean_name"].strip()
            and item["confidence"] in CONFIDENCE
            for item in candidates
        )
    )
    if not valid:
        raise IdentifyError("모델 응답의 형식이 맞지 않아요. 다시 판별해 주세요.")
    return [{field: item[field].strip() for field in FIELDS} for item in candidates]


def build_graph(model, birds: list[Bird]):
    def ask_about(state, instructions):
        image = {"type": "image", "base64": state["image"], "mime_type": "image/jpeg"}
        messages = [SystemMessage(instructions),
                    HumanMessage(content=[image, {"type": "text", "text": "이 사진을 확인해 주세요."}])]
        reply = model.invoke(messages)
        stop = reply.response_metadata.get("stop_reason")
        if stop == "max_tokens":
            raise IdentifyError("모델 응답이 중간에 잘렸어요. 다시 판별해 주세요.")
        if stop == "refusal":
            raise IdentifyError("모델이 이 사진의 판별을 거절했어요. 다른 사진을 올려 주세요.")
        return reply.text.strip()

    def check_photo(state):
        reply = ask_about(state, "사진에 살아 있는 야생 또는 사육 새가 보이면 yes, 아니면 no만 출력하세요. "
                                 "그림, 인형, 조형물은 no입니다.").lower().strip(" .")
        if reply not in ("yes", "no"):
            raise IdentifyError("사진에 새가 있는지 확인하지 못했어요. 다시 판별해 주세요.")
        return {"is_bird": reply == "yes"}

    def identify(state):
        reply = ask_about(state, (
            "당신은 한국에서 관찰되는 새를 잘 아는 탐조 도우미입니다. 사진 속 가장 뚜렷한 새 한 종의 "
            "후보를 가능성이 높은 순서로 1~3개 고르세요. 확실하지 않으면 confidence를 낮추고 "
            "비슷한 새를 후보에 함께 넣으세요. 사진에서 실제로 보이는 특징만 근거로 쓰세요. "
            'JSON 객체 하나만 출력하세요: {"candidates": [{"korean_name": "국명", '
            '"scientific_name": "학명", "confidence": "높음|보통|낮음", '
            '"features": "사진에서 보이는 판단 근거", "caution": "헷갈릴 수 있는 새와 구별점"}]}'
        ))
        return {"candidates": parse_candidates(reply)}

    def match_list(state):
        matched = []
        for item in state["candidates"]:
            bird = find_bird(birds, item["korean_name"], item["scientific_name"])
            named = find_bird(birds, item["korean_name"], "")
            if bird and named and species_key(named.scientific_name) != species_key(bird.scientific_name):
                bird = None  # 국명과 학명이 서로 다른 새를 가리키면 확정하지 않아요.
            if bird:
                item = {**item, "korean_name": bird.korean_name,
                        "scientific_name": bird.scientific_name or item["scientific_name"]}
            matched.append({**item, "listed": bird is not None})
        return {"candidates": matched}

    graph = StateGraph(State)

    def add_node(name, node):
        def run(state):
            update = {"steps": [*state.get("steps", []), name]}
            try:
                update.update(node(state))
            except IdentifyError as error:
                update["error"] = str(error)
            except AnthropicError:
                update["error"] = "Claude 응답을 받지 못했어요. API 키와 연결 상태를 확인하세요."
            return update

        graph.add_node(name, run)

    add_node("check_photo", check_photo)
    add_node("identify", identify)
    add_node("match_list", match_list)
    graph.add_edge(START, "check_photo")
    graph.add_conditional_edges(
        "check_photo",
        lambda state: "identify" if "error" not in state and state["is_bird"] else "stop",
        {"identify": "identify", "stop": END},
    )
    graph.add_conditional_edges(
        "identify",
        lambda state: "stop" if "error" in state else "match_list",
        {"match_list": "match_list", "stop": END},
    )
    graph.add_edge("match_list", END)
    return graph.compile()


def identify_bird(jpeg: bytes, birds: list[Bird], *, model=None) -> State:
    if model is None:
        model = live_model()
    with tracing_context(enabled=False):
        result = build_graph(model, birds).invoke({"image": base64.b64encode(jpeg).decode("ascii")})
    result.pop("image", None)
    return result


def run_summary(result: State) -> str:
    steps = result["steps"]
    calls = sum(step != "match_list" for step in steps)
    return f"{' → '.join(['START', *steps, 'END'])} · 모델 호출 {calls}회"
