"""배포 화면용 사진 입력. 업로드 주소(PUT) 대신 화면 연결(websocket)로 사진을 받아요."""

import base64
import binascii
from collections.abc import MutableMapping

import streamlit as st


def remember_photo(sent: str | None, state: MutableMapping) -> bytes | None:
    """보낸 값은 한 번만 오므로 마지막 사진을 기억해요."""
    if sent:
        try:
            state["raw"] = base64.b64decode(sent.partition(",")[2], validate=True)
        except binascii.Error:
            pass
    return state.get("raw")


# 3MB 이하는 원본 그대로 보내 촬영일을 살리고, 더 크면 브라우저에서 줄여 보내요.
HTML = """
<button type="button" class="drop">
  <strong>사진 고르기 · 붙여넣기</strong>
  <span>복사한 새 사진을 ⌘V / Ctrl+V로 붙여넣거나, 여기를 눌러 고르면 바로 판별해요</span>
</button>
<input type="file" accept="image/jpeg,image/png" hidden>
<p class="status" role="status"></p>
"""

CSS = """
.drop { width: 100%; display: flex; flex-direction: column; gap: .35rem; align-items: center;
        padding: 1.4rem 1rem; border: 2px dashed var(--st-primary-color); border-radius: 1rem;
        background: transparent; color: var(--st-text-color); font: inherit; cursor: pointer; }
.drop strong { color: var(--st-primary-color); }
.drop span { font-size: .85rem; opacity: .75; }
.drop.over { background: var(--st-secondary-background-color); }
.status { margin: .4rem 0 0; font-size: .85rem; color: var(--st-text-color); }
"""

JS = """
const KEEP = 3 * 1024 * 1024;
const MAX_SIDE = 1568;

const asDataUrl = (blob) => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = reject;
    reader.readAsDataURL(blob);
});

async function shrink(file) {
    const image = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, MAX_SIDE / Math.max(image.width, image.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.width * scale);
    canvas.height = Math.round(image.height * scale);
    canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas.toDataURL("image/jpeg", 0.9);
}

export default function ({ parentElement, setTriggerValue }) {
    const drop = parentElement.querySelector(".drop");
    const input = parentElement.querySelector("input");
    const status = parentElement.querySelector(".status");

    async function send(file) {
        if (!["image/jpeg", "image/png"].includes(file.type)) {
            status.textContent = "JPG나 PNG 사진만 올릴 수 있어요.";
            return;
        }
        status.textContent = "사진을 보내고 있어요.";
        try {
            setTriggerValue("photo", file.size <= KEEP ? await asDataUrl(file) : await shrink(file));
            status.textContent = "";
        } catch (error) {
            status.textContent = "사진을 읽지 못했어요. 다른 사진으로 다시 시도해 주세요.";
        }
    }

    const firstImage = (list) => Array.from(list || []).find((file) => file.type.startsWith("image/"));

    function onPaste(event) {
        // 다른 탭이 열려 있을 때 붙여넣은 사진은 받지 않아요.
        if (!drop.getClientRects().length) return;
        const file = firstImage(event.clipboardData && event.clipboardData.files);
        if (!file) return;
        event.preventDefault();
        send(file);
    }

    drop.onclick = () => input.click();
    input.onchange = () => {
        if (input.files[0]) send(input.files[0]);
        input.value = "";
    };
    drop.ondragover = (event) => { event.preventDefault(); drop.classList.add("over"); };
    drop.ondragleave = () => drop.classList.remove("over");
    drop.ondrop = (event) => {
        event.preventDefault();
        drop.classList.remove("over");
        const file = firstImage(event.dataTransfer.files);
        if (file) send(file);
    };

    document.addEventListener("paste", onPaste);
    return () => document.removeEventListener("paste", onPaste);
}
"""

def pasted_photo() -> str | None:
    # 등록 정보는 서버 실행 단위라 화면을 그릴 때마다 등록해요. 같은 내용이면 그대로 덮어써요.
    component = st.components.v2.component("bird_photo", html=HTML, css=CSS, js=JS)
    return component(key="bird-photo", on_photo_change=lambda: None).photo
