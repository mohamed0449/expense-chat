"""The call to the model: the settings, the request and the retries."""

import os
import random
import time

import httpx
from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv(".env")

BASE_URL = os.environ.get("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai"
API_KEY = (os.environ.get("LLM_API_KEY") or "").strip()
MODEL = os.environ.get("LLM_MODEL") or "gemini-3.5-flash-lite"
REASONING_EFFORT = os.environ.get("LLM_REASONING_EFFORT") or "low"
TIMEOUT = float(os.environ.get("LLM_TIMEOUT") or 30)

TRIES = 4
RETRY_STATUSES = [429, 500, 502, 503, 504]     # too many calls, or the service has a problem


class ServiceBusy(Exception):
    """All tries failed for a reason that may go away: no network, a timeout, a busy service."""


class SetupProblem(Exception):
    """The request was refused, for example because of a wrong key. Trying again doesn't help."""


def call_model(messages: list[dict], answer_class: type[BaseModel], on_retry=None) -> str:
    """Send the messages and return the text the model wrote. `on_retry` is called before each new try."""
    if not API_KEY:
        raise SetupProblem("LLM_API_KEY is missing in .env")

    body = {
        "model": MODEL,
        "messages": messages,
        "reasoning_effort": REASONING_EFFORT,
        # Structured output: the model has to answer with JSON that fits this class.
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": answer_class.__name__,
                "strict": True,
                "schema": answer_class.model_json_schema(),
            },
        },
    }
    url = BASE_URL.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {API_KEY}"}
    problem = ""

    for attempt in range(TRIES):
        if attempt > 0:
            if on_retry:
                on_retry(attempt + 1, TRIES)
            time.sleep(2**attempt + random.random())     # 2, 4, 8 seconds, plus a random part
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=TIMEOUT)
        except httpx.TransportError as error:     # no network, or no answer in time
            problem = type(error).__name__
            continue
        if response.status_code in RETRY_STATUSES:
            problem = f"status {response.status_code}"
            continue
        if response.status_code != 200:     # 400, 401, 403, 404: the same request would fail again
            raise SetupProblem(f"status {response.status_code}: {response.text[:300]}")
        return text_of(response)

    raise ServiceBusy(f"no success after {TRIES} tries, last problem: {problem}")


def text_of(response: httpx.Response) -> str:
    """The text in the reply, or an empty text. An empty text then fails the check in reader.py."""
    try:
        return response.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError):
        return ""
