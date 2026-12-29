"""Everything that is kept: a SQLite database and a folder with the photos.

A message is stored before the model sees it, so a failure later can't lose it.

Message status:  received -> done, failed or change_requested (finance has to look at it)
Expense status:  saved, waiting (the amount isn't known yet, so it's empty) or cancelled
"""

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import demo

DATA = Path(__file__).parent / "data"

TABLES = """
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    technician TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    text TEXT NOT NULL,
    photos TEXT NOT NULL,           -- a JSON list of file names
    status TEXT NOT NULL,
    reply TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    technician TEXT NOT NULL,
    expense_date TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    vendor TEXT,
    amount REAL,
    currency TEXT NOT NULL,
    photos TEXT NOT NULL,
    status TEXT NOT NULL,
    question TEXT,
    CHECK (status != 'saved' OR amount > 0)     -- the database itself refuses a saved expense without an amount
);
"""


def data_folder() -> Path:
    return demo.folder_for_visitor(DATA)


@contextmanager
def database():
    """Open the database. Everything inside one `with` block is stored together, or not at all."""
    folder = data_folder()
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "expenses.db", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.executescript(TABLES)
        with db:     # commits at the end, or undoes everything after an error
            yield db
    finally:
        db.close()


def to_dict(row: sqlite3.Row) -> dict:
    return {**dict(row), "photos": json.loads(row["photos"])}


# Messages

def add_message(technician: str, text: str, files: list[tuple[str, bytes]]) -> int:
    """Keep a message and its photos, given as (file name, content). Returns the id of the message."""
    folder = data_folder() / "photos"
    folder.mkdir(parents=True, exist_ok=True)
    photos = []
    for name, content in files:
        # The name comes from the content, so the same photo always gets the same name.
        photo = hashlib.sha256(content).hexdigest()[:20] + Path(name).suffix.lower()
        (folder / photo).write_bytes(content)
        photos.append(photo)
    with database() as db:
        return db.execute(
            "INSERT INTO messages (technician, sent_at, text, photos, status) VALUES (?, ?, ?, ?, 'received')",
            (technician, datetime.now().isoformat(sep=" ", timespec="seconds"), text, json.dumps(photos)),
        ).lastrowid


def photo_path(photo: str) -> Path:
    return data_folder() / "photos" / photo


def get_message(message_id: int) -> dict:
    with database() as db:
        return to_dict(db.execute("SELECT * FROM messages WHERE id = ?", (message_id,)).fetchone())


def last_messages(technician: str, limit: int = 30) -> list[dict]:
    """The latest messages of one technician, oldest first."""
    with database() as db:
        rows = db.execute(
            "SELECT * FROM messages WHERE technician = ? ORDER BY id DESC LIMIT ?", (technician, limit)
        ).fetchall()
    return [to_dict(row) for row in reversed(rows)]


def open_messages() -> list[dict]:
    """Messages that didn't become expenses and need a person."""
    with database() as db:
        rows = db.execute("SELECT * FROM messages WHERE status != 'done' ORDER BY id").fetchall()
    return [to_dict(row) for row in rows]


def fail_message(message_id: int, reply: str) -> None:
    """Mark a message as failed, unless another click or tab has already finished it."""
    with database() as db:
        db.execute(
            "UPDATE messages SET status = 'failed', reply = ? WHERE id = ? AND status IN ('received', 'failed')",
            (reply, message_id),
        )


def mark_handled(message_id: int) -> None:
    """Finance has dealt with this message by hand."""
    with database() as db:
        db.execute("UPDATE messages SET status = 'done' WHERE id = ?", (message_id,))


# Expenses

def finish_message(message: dict, status: str, reply: str, expenses: list[dict]) -> None:
    """Store the expenses of a message and its reply in one step."""
    with database() as db:
        changed = db.execute(
            "UPDATE messages SET status = ?, reply = ? WHERE id = ? AND status IN ('received', 'failed')",
            (status, reply, message["id"]),
        ).rowcount
        if not changed:     # a second click or tab already finished it, so don't store the expenses twice
            return
        for expense in expenses:
            values = {**expense, "photos": json.dumps(expense["photos"]), "technician": message["technician"]}
            if expense["id"] is None:
                db.execute(
                    """INSERT INTO expenses (message_id, technician, expense_date, category, description, vendor,
                                             amount, currency, photos, status, question)
                       VALUES (:message_id, :technician, :expense_date, :category, :description, :vendor,
                               :amount, :currency, :photos, :status, :question)""",
                    {**values, "message_id": message["id"]},
                )
            else:     # an answer: complete the expense that was waiting for it
                changed = db.execute(
                    """UPDATE expenses SET expense_date = :expense_date, category = :category,
                           description = :description, vendor = :vendor, amount = :amount, currency = :currency,
                           photos = :photos, status = :status, question = :question
                       WHERE id = :id AND technician = :technician AND status = 'waiting'""",
                    values,
                ).rowcount
                if not changed:
                    raise RuntimeError(f"expense {expense['id']} isn't waiting any more")


def waiting_expenses(technician: str) -> list[dict]:
    with database() as db:
        rows = db.execute(
            "SELECT * FROM expenses WHERE technician = ? AND status = 'waiting' ORDER BY id", (technician,)
        ).fetchall()
    return [to_dict(row) for row in rows]


def photo_already_saved(photo: str) -> bool:
    with database() as db:
        row = db.execute(
            "SELECT 1 FROM expenses WHERE status = 'saved' AND photos LIKE ?", (f"%{photo}%",)
        ).fetchone()
    return row is not None


def all_expenses() -> list[dict]:
    """Every expense, with the text of the message it came from."""
    with database() as db:
        rows = db.execute(
            """SELECT expenses.*, messages.text AS message, messages.sent_at
               FROM expenses JOIN messages ON messages.id = expenses.message_id ORDER BY expenses.id DESC"""
        ).fetchall()
    return [to_dict(row) for row in rows]


def cancel_expense(expense_id: int) -> None:
    """The row stays in the database, but it no longer counts."""
    with database() as db:
        db.execute("UPDATE expenses SET status = 'cancelled' WHERE id = ?", (expense_id,))
