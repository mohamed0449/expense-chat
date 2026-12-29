"""Check the real model with a few messages before you trust it: uv run try_model.py

It uses your key and makes about 8 calls. It works in a temporary folder, so your saved expenses aren't touched.
"""

import tempfile
from pathlib import Path

import reader
import storage

SAMPLES = Path(__file__).parent / "samples"

# The text, the photo, and the amounts we expect. None means that the app has to ask.
CASES = [
    ("دفعت 120 بنزين", None, [120]),
    ("بنزين ٣٥٠ وركنة ٢٠ وغدا ٩٥", None, [350, 20, 95]),
    ("Paid 60 for parking yesterday and bought a pump seal", None, [60, None]),
    ("ركنة حوالي 20 أو 30", None, [None]),
    ("", "receipt_clear.jpg", [270.5]),
    ("", "receipt_torn.jpg", [None]),
    ("صباح الخير", None, []),
]


def main() -> None:
    passed = 0
    for number, (text, photo, expected) in enumerate(CASES, start=1):
        files = [(photo, (SAMPLES / photo).read_bytes())] if photo else []
        technician = f"test {number}"     # a new name each time, so that the cases don't mix
        message_id = storage.add_message(technician, text, files)
        reader.process_message(message_id, "English", on_retry=lambda a, t: print(f"  trying again, {a} of {t}"))
        message = storage.get_message(message_id)
        amounts = [row["amount"] for row in storage.all_expenses() if row["technician"] == technician]
        good = message["status"] == "done" and sorted(map(str, amounts)) == sorted(str(a and float(a)) for a in expected)
        passed += good
        print(f"{'OK   ' if good else 'WRONG'} {text or photo}\n{message['reply']}\n")
    print(f"{passed} of {len(CASES)} as expected")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        storage.DATA = Path(folder)
        main()
