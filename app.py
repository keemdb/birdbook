"""탐조도감 화면."""

import base64
import hashlib
import threading
from collections.abc import Callable, MutableMapping
from datetime import date
from pathlib import Path

import streamlit as st

from birdlist import find_bird, load_birds
from graph import IdentifyError, identify_bird, run_summary
from photos import PhotoError, prepare_photo
from storage import Birdbook, group_by_species
from theme import STYLE
from uploader import pasted_photo, remember_photo

UPLOAD_KEYS = ("upload", "photo", "upload_error", "job")
MANUAL = "직접 고르기"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def new_job() -> dict:
    """사진 한 장의 진행 상태.

    Streamlit은 실행 중에 클릭이 오면 새 스레드를 시작하고 이전 스레드의 session_state 쓰기를 버려요.
    그래서 결과는 이 dict 안에 담고, 겹친 실행은 lock으로 막아요.
    """
    return {"lock": threading.Lock(), "tried": False, "result": None, "error": None, "runs": 0, "saved": False}


def identify_once(job: dict, run: Callable) -> None:
    """판별 중에 또 누르면 새로 호출하지 않고 진행 중인 결과를 같이 써요."""
    waited = not job["lock"].acquire(blocking=False)
    if waited:
        job["lock"].acquire()
    try:
        if waited and job["result"]:
            return
        job.update(tried=True, result=None, error=None)
        result = run()
        job["runs"] += 1
        job["result"] = result
    finally:
        job["lock"].release()


def handle_upload(raw: bytes | None, state: MutableMapping) -> None:
    """사진이 바뀌면 이전 판별 결과를 지우고 새 사진을 준비해요."""
    current = digest(raw) if raw is not None else None
    if current == state.get("upload"):
        return
    for key in UPLOAD_KEYS:
        state.pop(key, None)
    if raw is None:
        return
    state["upload"] = current
    state["job"] = new_job()
    try:
        state["photo"] = prepare_photo(raw)
    except PhotoError as error:
        state["upload_error"] = str(error)


def register(book: Birdbook, state: MutableMapping, korean_name: str, scientific_name: str,
             listed: bool, seen_on: date, place: str, memo: str) -> int | None:
    """올린 사진 한 장은 한 번만 등록해요."""
    if "photo" not in state:
        return None
    job = state["job"]
    with job["lock"]:
        if job["saved"]:
            return None
        sighting_id = book.add(state["photo"].jpeg, korean_name, scientific_name, listed, seen_on, place, memo)
        job["saved"] = True
    return sighting_id


def remember_upload(sent, state: MutableMapping) -> bytes | None:
    """입력창의 값은 보낸 순간에만 있어서, 마지막으로 보낸 사진을 기억해요."""
    if sent and sent.files:
        state["raw"] = sent.files[0].getvalue()
    return state.get("raw")


def uploaded_bytes() -> bytes | None:
    sent = st.chat_input("복사한 새 사진을 붙여넣고(⌘V / Ctrl+V) Enter를 누르면 바로 판별해요",
                         accept_file=True, file_type=["jpg", "jpeg", "png"])
    if sent and not sent.files:
        st.info("글만으로는 판별할 수 없어요. 사진을 붙여넣거나 첨부해 주세요.")
    return remember_upload(sent, st.session_state)


def pasted_bytes() -> bytes | None:
    return remember_photo(pasted_photo(), st.session_state)


def picture(source: bytes | Path, inline: bool):
    """inline이면 사진을 화면 데이터에 담아요. 서버가 여러 개인 배포에서는 /media 주소가 깨져요."""
    if inline:
        data = source if isinstance(source, bytes) else source.read_bytes()
        return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")
    return source if isinstance(source, bytes) else str(source)


def mark(listed: bool) -> str:
    return "목록에 있음" if listed else "확인 필요"


def register_form(book, birds, candidates):
    key = st.session_state.upload  # 사진이 바뀌면 입력칸도 새로 시작해요.
    labels = [f"{item['korean_name']} (확신 {item['confidence']})" for item in candidates]
    choice = st.radio("어떤 새로 등록할까요?", [*range(len(labels)), MANUAL],
                      format_func=lambda i: i if i == MANUAL else labels[i],
                      key=f"choice-{key}-{st.session_state.job['runs']}")  # 다시 판별하면 선택도 처음으로
    if choice == MANUAL:
        picked = st.selectbox("새 목록에서 찾기", birds, index=None, key=f"pick-{key}",
                              format_func=lambda bird: f"{bird.korean_name} ({bird.scientific_name})")
        typed = st.text_input("목록에 없으면 이름을 직접 입력", key=f"typed-{key}").strip()
        bird = find_bird(birds, typed, "") if typed else picked
        name = bird.korean_name if bird else typed
        latin = bird.scientific_name if bird else ""
        listed = bird is not None
    else:
        item = candidates[choice]
        name, latin, listed = item["korean_name"], item["scientific_name"], item["listed"]

    seen_on = st.date_input("날짜", value=st.session_state.photo.taken_on or date.today(),
                            min_value=date(1900, 1, 1), key=f"day-{key}")
    place = st.text_input("장소 (선택)", key=f"place-{key}")
    memo = st.text_area("메모 (선택)", key=f"memo-{key}")

    if st.session_state.job["saved"]:
        st.success("도감에 등록했어요.")
    elif st.button("도감에 등록", type="primary", key=f"save-{key}"):
        try:
            register(book, st.session_state, name, latin, listed, seen_on, place, memo)
        except ValueError as error:
            st.error(str(error))
        else:
            st.rerun()


def new_record(book, birds, hosted):
    st.caption("사진을 올리면 바로 Anthropic API로 전송해 판별해요. 촬영 위치 같은 사진 속 부가 정보는 지우고 보냅니다.")
    handle_upload(pasted_bytes() if hosted else uploaded_bytes(), st.session_state)
    if "upload_error" in st.session_state:
        st.error(st.session_state.upload_error)
    if "photo" not in st.session_state:
        return
    st.image(picture(st.session_state.photo.jpeg, hosted))

    job, jpeg = st.session_state.job, st.session_state.photo.jpeg
    # 새 사진은 바로 판별해요. 실패해도 저절로 다시 호출하지 않아요.
    retry = st.button("다시 판별")
    if retry or not job["tried"]:
        try:
            with st.spinner("사진 속 새를 살펴보고 있어요."):
                identify_once(job, lambda: identify_bird(jpeg, birds))
        except IdentifyError as error:
            job["error"] = str(error)
    elif job["lock"].locked():  # 판별 중에 다른 곳을 눌렀으면 끝날 때까지 기다려요.
        with st.spinner("사진 속 새를 살펴보고 있어요."), job["lock"]:
            pass
    if job["error"]:
        st.error(job["error"])

    result = job["result"]
    if not result:
        return
    st.caption(run_summary(result))
    if "error" in result:
        st.error(result["error"])
        return
    if not result["is_bird"]:
        st.info("사진에서 새를 찾지 못했어요. 새가 잘 보이는 사진으로 다시 올려 주세요.")
        return

    for item in result["candidates"]:
        with st.container(border=True):
            st.subheader(item["korean_name"])
            st.markdown(f"*{item['scientific_name']}* · 확신: **{item['confidence']}** · {mark(item['listed'])}")
            st.text(f"판단 근거: {item['features']}")
            st.text(f"헷갈릴 수 있는 점: {item['caution']}")
    st.caption("목록 확인은 이름이 있는지만 확인해요. 사진 판별이 맞는지는 직접 확인해 주세요.")
    register_form(book, birds, result["candidates"])


def home(book, inline):
    """최근 기록을 게시글처럼 보여 줘요."""
    sightings = book.all()
    if not sightings:
        st.info("아직 등록한 새가 없어요. 아래 '작성'에서 첫 새를 기록해 보세요.")
        return
    with st.container(border=True):
        st.markdown(f":material/explore: **나의 탐조 기록**  \n"
                    f"만난 새 {len(group_by_species(sightings))}종 · 기록 {len(sightings)}건")
    for sighting in sightings:
        with st.container(border=True):
            st.markdown(f"**{sighting.korean_name}**")
            st.caption(" · ".join(filter(None, [sighting.seen_on.isoformat(), sighting.place])))
            if sighting.memo:
                st.text(sighting.memo)
            if sighting.photo_path.exists():
                st.image(picture(sighting.photo_path, inline), width="stretch")
            badge, remove = st.columns([3, 1], vertical_alignment="center")
            badge.badge(mark(sighting.listed), color="green" if sighting.listed else "gray")
            if remove.button("삭제", key=f"delete-{sighting.id}", type="tertiary"):
                book.delete(sighting.id)
                st.rerun()


def species_book(book, inline):
    """만난 새를 종별로 모아 보여 줘요."""
    sightings = book.all()
    if not sightings:
        st.info("아직 도감이 비어 있어요.")
        return
    groups = group_by_species(sightings)
    st.subheader(f"만난 새 {len(groups)}종")
    for group in groups:
        first = group[0]
        with st.expander(f"{first.korean_name} {len(group)}건"):
            if first.scientific_name:
                st.markdown(f"*{first.scientific_name}*")
            columns = st.columns(3)
            for index, sighting in enumerate(group):
                if sighting.photo_path.exists():
                    columns[index % 3].image(picture(sighting.photo_path, inline), caption=sighting.seen_on.isoformat())


def render(data_dir: Path, notice: str = "", hosted: bool = False) -> None:
    st.set_page_config(page_title="탐조도감", page_icon="🐦")
    st.html(STYLE)
    st.markdown("## :green[:material/raven:] 탐조도감")
    if notice:
        st.warning(notice, icon=":material/public:")
    book = Birdbook(data_dir)
    try:
        birds = load_birds(Path(data_dir) / "birds_kr.csv")
    except ValueError as error:
        st.error(str(error))
        birds = []
    if not birds:
        st.warning("새 목록이 없어 모든 후보가 '확인 필요'로 표시돼요. "
                   "README를 보고 convert_birdlist.py로 목록을 준비해 주세요.",
                   icon=":material/campaign:")

    home_tab, book_tab, new_tab = st.tabs(
        [":material/home: 홈", ":material/menu_book: 도감", ":material/add_circle: 작성"])
    # 작성에서 등록한 기록이 홈과 도감에 바로 보이도록 st.rerun으로 다시 그려요.
    with new_tab:
        new_record(book, birds, hosted)
    with home_tab:
        home(book, hosted)
    with book_tab:
        species_book(book, hosted)


if __name__ == "__main__":
    render(Path(__file__).with_name("data"))
