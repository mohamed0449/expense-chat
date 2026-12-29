"""The public demo. It is on only when DEMO_MODE is "1", so the normal app doesn't use any of this.

Anyone can open a public link, and the app has no login. So in the demo every visitor gets their own folder,
and can't see or change what other visitors sent.
"""

import os
import re
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

load_dotenv(".env")
DEMO = os.environ.get("DEMO_MODE") == "1"

NOTICE = """**Public demo.** Please use invented expenses and receipts only: they are sent to Google's Gemini API.
Only you see what you send here, and it is deleted when the demo restarts."""


def start_page() -> None:
    """Give the visitor an id and show the notice. The id is also in the address, so it survives a refresh."""
    if not DEMO:
        return
    visitor = st.query_params.get("visitor", "")
    if not re.fullmatch(r"[0-9a-f]{32}", visitor):     # it becomes a folder name, so accept nothing else
        visitor = st.session_state.get("visitor") or uuid.uuid4().hex
    st.session_state["visitor"] = visitor
    st.query_params["visitor"] = visitor
    st.info(NOTICE)


def folder_for_visitor(data: Path) -> Path:
    return data / "demo" / st.session_state["visitor"] if DEMO else data
