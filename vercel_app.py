"""Vercel에서 여는 ASGI 진입점."""

from pathlib import Path

import streamlit as st

app = st.App(Path(__file__).with_name("vercel_main.py"))
