"""The model is replaced by prepared answers, so these tests need no key and no internet."""

import io
import json

import httpx
import pytest
from PIL import Image

import llm
import reader
import storage
from texts import TEXTS

SAY = TEXTS["English"]


@pytest.fixture(autouse=True)
def empty_data(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DATA", tmp_path)
    monkeypatch.setattr(llm, "API_KEY", "test")
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)


def expense(**changes) -> dict:
    return {
        "answers_id": None, "source": "text", "amount": 120, "amount_quote": "120", "amount_is_clear": True,
        "currency": "EGP", "category": "fuel", "description": "fuel", "vendor": None, "expense_date": None,
        "question": None, **changes,
    }


def answer(*expenses, asks_for_change=False) -> httpx.Response:
    text = json.dumps({"expenses": expenses, "asks_for_change": asks_for_change})
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def service(monkeypatch, *replies) -> list[dict]:
    """Let the service give these replies, one after the other. Returns the list of requests it receives."""
    replies, requests = list(replies), []

    def post(url, json, headers, timeout):
        requests.append(json)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(llm.httpx, "post", post)
    return requests


def send(text="", files=()) -> dict:
    message_id = storage.add_message("Ali", text, list(files))
    reader.process_message(message_id, "English")
    return storage.get_message(message_id)


def photo(color="white") -> tuple[str, bytes]:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 40), color).save(buffer, "PNG")
    return "receipt.png", buffer.getvalue()


def test_clear_message_is_saved(monkeypatch):
    service(monkeypatch, answer(expense(category="fuel")))
    message = send("دفعت 120 بنزين")
    [row] = storage.all_expenses()
    assert (row["status"], row["amount"], row["technician"]) == ("saved", 120, "Ali")
    assert row["expense_date"] == message["sent_at"][:10]
    assert "120.00 EGP" in message["reply"]


def test_three_expenses_one_unclear(monkeypatch):
    service(monkeypatch, answer(
        expense(), expense(amount=20, category="parking"),
        expense(amount=None, amount_is_clear=False, category="meals", question="How much was lunch?"),
    ))
    message = send("120 fuel, 20 parking and lunch")
    assert [row["amount"] for row in storage.all_expenses()] == [None, 20, 120]
    assert "How much was lunch?" in message["reply"]


@pytest.mark.parametrize("changes", [
    {"amount": 150},                                     # not written in the message
    {"amount": 120, "amount_is_clear": False},           # the model has doubts
    {"amount": 0},
    {"amount": -120},
    {"source": "photo", "amount_quote": "120"},          # there is no photo
])
def test_uncertain_amount_is_never_stored(monkeypatch, changes):
    service(monkeypatch, answer(expense(**changes)))
    send("fuel, a hundred and something")
    [row] = storage.all_expenses()
    assert row["status"] == "waiting" and row["amount"] is None and row["question"]


def test_short_answer_completes_the_waiting_expense(monkeypatch):
    service(monkeypatch, answer(expense(amount=None, amount_is_clear=False, question="How much?")))
    send("bought fuel")
    waiting_id = storage.waiting_expenses("Ali")[0]["id"]
    requests = service(monkeypatch, answer(expense(answers_id=waiting_id)))
    send("١٢٠")
    [row] = storage.all_expenses()
    assert (row["id"], row["status"], row["amount"]) == (waiting_id, "saved", 120)
    assert "How much?" in requests[0]["messages"][0]["content"]     # the model saw our question


def test_yes_confirms_the_amount_we_asked_about(monkeypatch):
    service(monkeypatch, answer(expense()))
    send("دفعت مية وعشرين بنزين")
    waiting = storage.waiting_expenses("Ali")[0]
    assert "120 EGP" in waiting["question"]
    service(monkeypatch, answer(expense(answers_id=waiting["id"])))
    send("yes")
    assert storage.all_expenses()[0]["status"] == "saved"


def test_photo_amount_must_match_what_was_copied(monkeypatch):
    service(monkeypatch, answer(expense(source="photo", amount=310.5, amount_quote="TOTAL 310.50")))
    send(files=[photo()])
    service(monkeypatch, answer(expense(source="photo", amount=310.5, amount_quote="TOTAL 3?0.50")))
    send(files=[photo("black")])
    assert [row["status"] for row in storage.all_expenses()] == ["waiting", "saved"]


def test_same_photo_is_not_paid_twice(monkeypatch):
    service(monkeypatch, answer(expense(source="photo")))
    send(files=[photo()])
    assert send(files=[photo()])["reply"] == SAY["duplicate"]     # and the model isn't called
    assert len(storage.all_expenses()) == 1


def test_change_request_goes_to_finance(monkeypatch):
    service(monkeypatch, answer(asks_for_change=True))
    message = send("the fuel was 130, not 120")
    assert message["status"] == "change_requested" and storage.open_messages() and not storage.all_expenses()


def test_message_without_expense_says_so(monkeypatch):
    service(monkeypatch, answer())
    assert send("good morning")["reply"] == SAY["nothing"]


def test_temporary_failures_are_tried_again(monkeypatch):
    requests = service(monkeypatch, httpx.Response(429), httpx.ReadTimeout("slow"), httpx.Response(503),
                       answer(expense()))
    assert send("120 fuel")["status"] == "done" and len(requests) == 4


def test_when_all_tries_fail_the_message_is_kept_and_can_be_read_later(monkeypatch):
    service(monkeypatch, *[httpx.ConnectError("no network")] * llm.TRIES)
    message = send("120 fuel")
    assert message["status"] == "failed" and message["reply"] == SAY["fail_busy"]
    assert [m["text"] for m in storage.open_messages()] == ["120 fuel"]
    service(monkeypatch, answer(expense()))
    reader.process_message(message["id"], "English")
    assert storage.all_expenses()[0]["amount"] == 120 and not storage.open_messages()


def test_wrong_key_stops_at_once(monkeypatch):
    requests = service(monkeypatch, httpx.Response(401, text="bad key"))
    assert send("120 fuel")["reply"] == SAY["fail_setup"] and len(requests) == 1


def test_missing_key(monkeypatch):
    monkeypatch.setattr(llm, "API_KEY", "")
    assert send("120 fuel")["reply"] == SAY["fail_setup"]


def test_wrong_answer_goes_back_to_the_model_once(monkeypatch):
    broken = httpx.Response(200, json={"choices": [{"message": {"content": '{"expenses": [{"amount": '}}]})
    requests = service(monkeypatch, broken, answer(expense()))
    assert send("120 fuel")["status"] == "done"
    assert "failed this check" in requests[1]["messages"][-1]["content"]
    service(monkeypatch, httpx.Response(200, text="<html>"), answer(expense(answers_id=99)))
    assert send("120 fuel")["reply"] == SAY["fail_reading"]


def test_broken_photo(monkeypatch):
    assert send(files=[("receipt.jpg", b"not a photo")])["reply"] == SAY["fail_photo"]


def test_unexpected_error_is_told_too(monkeypatch):
    service(monkeypatch, KeyError("surprise"))
    assert send("120 fuel")["reply"] == SAY["fail_unknown"]


def test_finishing_twice_stores_once(monkeypatch):
    service(monkeypatch, answer(expense()), answer(expense()))
    message = send("120 fuel")
    reader.process_message(message["id"], "English")
    assert len(storage.all_expenses()) == 1


def test_numbers():
    assert reader.numbers_in("١٢٠ and ١٢٠٫٥, 1,250.75 or 12,50") == {120, 120.5, 1250.75, 12.5}


def test_both_languages_have_the_same_texts():
    assert TEXTS["English"].keys() == TEXTS["العربية"].keys()
