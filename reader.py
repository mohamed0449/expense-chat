"""From a stored message to stored expenses. The model reads, and the code here decides what is saved."""

import base64
import io
import logging
import re
from datetime import date

from PIL import Image, ImageOps
from pydantic import ValidationError

import storage
from llm import ServiceBusy, SetupProblem, call_model
from models import Expense, Reading
from texts import TEXTS

RULES = """You read messages from field technicians in Egypt who report what they paid for work.
A message is text, photos of receipts, or both. It can be in Egyptian Arabic, English or a mix.

Return one entry for each expense:
- One message can hold several expenses. A receipt with many items is ONE expense: use the final total paid.
- If the text and a photo describe the same payment, return it once. If their amounts differ, the amount isn't clear.
- Never guess, estimate or calculate an amount. If it is missing, blurred, cut off, or could be read in two ways,
  set amount to null and amount_is_clear to false, and write a short question in {language}.
- Still return an expense whose amount you can't read. Don't leave it out.
- amount_quote is copied exactly as it is written, with the same digits.
- expense_date is null unless the message or receipt gives a date, or a word like "yesterday".
- Write description in the language of the message.
- A greeting, a question or a photo that isn't about a payment has no expenses.

Waiting expenses were reported earlier, and we asked the technician about them. If this message answers one of them,
return that expense with its id in answers_id and all its fields filled in. If the technician only says yes, use the
amount from our question. If the answer doesn't settle the amount, keep the amount null and ask again.
If you can't tell which waiting expense is meant, ask again and don't pick one.
Don't return waiting expenses that this message says nothing about.

If the message wants to correct or cancel an expense that isn't in the waiting list, set asks_for_change to true and
don't return that expense.

The message was sent on {sent_on}.
Waiting expenses:
{waiting}"""


class BadPhoto(Exception):
    """The attached file can't be opened as an image."""


def process_message(message_id: int, language: str, on_retry=None) -> None:
    """Read one stored message. Every way this can end leaves a reply for the technician."""
    say = TEXTS[language]
    try:
        message = storage.get_message(message_id)
        if any(storage.photo_already_saved(photo) for photo in message["photos"]):
            storage.finish_message(message, "done", say["duplicate"], [])
            return
        waiting = {expense["id"]: expense for expense in storage.waiting_expenses(message["technician"])}
        reading = read_message(message, waiting, language, on_retry)
        rows = [to_row(expense, message, waiting, say) for expense in reading.expenses]
        status = "change_requested" if reading.asks_for_change else "done"
        storage.finish_message(message, status, write_reply(rows, reading.asks_for_change, say), rows)
        return
    except ServiceBusy as error:
        problem, reason = "fail_busy", error
    except SetupProblem as error:
        problem, reason = "fail_setup", error
    except ValidationError as error:
        problem, reason = "fail_reading", error
    except BadPhoto as error:
        problem, reason = "fail_photo", error
    except Exception as error:     # the technician must hear about a failure we didn't think of, too
        problem, reason = "fail_unknown", error
    logging.error("message %s: %s: %s", message_id, problem, reason)     # the details, for the terminal
    storage.fail_message(message_id, say[problem])


def read_message(message: dict, waiting: dict[int, dict], language: str, on_retry=None) -> Reading:
    """Ask the model, and check its answer. A wrong answer goes back once, together with the error."""
    waiting_list = "\n".join(
        f"- id {e['id']}: {e['category']}, {e['description']}, vendor {e['vendor']}, {e['currency']}, "
        f"date {e['expense_date']}. We asked: {e['question']}"
        for e in waiting.values()
    )
    rules = RULES.format(
        language="Egyptian Arabic" if language != "English" else "English",
        sent_on=message["sent_at"][:10],
        waiting=waiting_list or "none",
    )
    content = [{"type": "text", "text": message["text"] or "(no text, only photos)"}]
    for photo in message["photos"]:
        content.append({"type": "image_url", "image_url": {"url": photo_for_model(photo)}})
    messages = [{"role": "system", "content": rules}, {"role": "user", "content": content}]

    # Pydantic checks the shape, and also that every answers_id is really waiting.
    check = {"waiting_ids": set(waiting)}
    answer = call_model(messages, Reading, on_retry)
    try:
        return Reading.model_validate_json(answer, context=check)
    except ValidationError as error:
        messages.append({"role": "assistant", "content": answer or "(empty)"})
        messages.append({"role": "user", "content": f"Your answer failed this check. Correct it:\n{error}"})
    return Reading.model_validate_json(call_model(messages, Reading, on_retry), context=check)


def photo_for_model(photo: str) -> str:
    """The photo as text for the request: turned upright, made smaller, and encoded in base64."""
    try:
        with Image.open(storage.photo_path(photo)) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((2000, 2000))
            buffer = io.BytesIO()
            image.save(buffer, "JPEG", quality=90)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise BadPhoto(photo) from error
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def numbers_in(text: str) -> set[float]:
    """All numbers written in a text. Arabic digits count too: ١٢٠ is 120."""
    text = text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,"))
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)     # 1,250 is 1250
    text = text.replace(",", ".")                           # 12,50 is 12.50
    return {float(number) for number in re.findall(r"\d+(?:\.\d+)?", text)}


def question_about(expense: Expense, message: dict, waiting: dict | None, say: dict) -> str | None:
    """The question to ask before this expense can be saved, or None if the amount is certain.

    We don't rely on the model alone. The amount must also be written somewhere as a number.
    """
    if expense.amount is None or expense.amount <= 0 or not expense.amount_is_clear:
        return expense.question or say["ask_amount"]
    if expense.source == "photo" and message["photos"]:
        # Code can't read the photo, so it checks the amount against the characters the model copied from it.
        found = numbers_in(expense.amount_quote or "")
        return None if expense.amount in found else say["ask_amount"]
    # For text, look in the message itself. After a "yes", the amount is in the question we asked.
    found = numbers_in(message["text"] + " " + (waiting["question"] if waiting else ""))
    if expense.amount in found:
        return None
    return say["ask_confirm"].format(amount=f"{expense.amount:g}", currency=expense.currency)


def to_row(expense: Expense, message: dict, waiting: dict[int, dict], say: dict) -> dict:
    """The expense as it goes into the database."""
    old = waiting.get(expense.answers_id)
    question = question_about(expense, message, old, say)
    sent_on = message["sent_at"][:10]
    day = expense.expense_date
    has_date = day is not None and day <= date.fromisoformat(sent_on)     # a day in the future is a misreading
    return {
        "id": expense.answers_id,
        "expense_date": day.isoformat() if has_date else (old["expense_date"] if old else sent_on),
        "date_was_given": has_date or old is not None,
        "category": expense.category,
        "description": expense.description,
        "vendor": expense.vendor,
        "amount": None if question else round(expense.amount, 2),     # an uncertain amount is never stored
        "currency": expense.currency.upper(),
        "photos": (old["photos"] if old else []) + message["photos"],
        "status": "waiting" if question else "saved",
        "question": question,
    }


def keep_order(text: str) -> str:
    """Wrap a text in invisible marks, so that mixing Arabic and English keeps the order."""
    return f"\u2068{text}\u2069"


def write_reply(rows: list[dict], asks_for_change: bool, say: dict) -> str:
    """The reply is written by code, so it always says what really went into the database."""
    saved = [row for row in rows if row["status"] == "saved"]
    asking = [row for row in rows if row["status"] == "waiting"]
    lines = []
    if saved:
        lines.append(say["saved"])
        for row in saved:
            day = keep_order(row["expense_date"]) + ("" if row["date_was_given"] else f" ({say['used_today']})")
            money = keep_order(f"{row['amount']:,.2f} {row['currency']}")
            lines.append(f"• {say[row['category']]}: {money}, {keep_order(row['description'])}, {day}")
    if asking:
        lines.append(say["asking"])
        for row in asking:
            lines.append(f"• {say[row['category']]}, {keep_order(row['description'])}: {keep_order(row['question'])}")
    if asks_for_change:
        lines.append(say["change"])
    return "\n".join(lines) or say["nothing"]
