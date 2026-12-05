"""Vercel에서 여는 ASGI 진입점."""

import os
import tempfile
from pathlib import Path

# Vercel의 홈 폴더는 읽기 전용이에요. Streamlit이 접속 때 쓰는 파일을 임시 폴더로 보내요.
if not os.access(Path.home(), os.W_OK):
    os.environ["HOME"] = tempfile.gettempdir()

import streamlit as st

app = st.App(Path(__file__).with_name("vercel_main.py"))
