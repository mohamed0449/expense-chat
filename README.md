# Expense chat
**[Try the live demo](https://tareeq-expenses.streamlit.app)**

A chat app that turns messages and receipt photos, in Arabic or English, into checked expense records.
When it isn't sure about an amount, it asks. It never guesses.

![A torn receipt: the app asks for the total, and saves the expense after the answer](docs/torn-receipt.png)

*The total on this receipt is torn off, so the app asks for it before it saves anything.*

## The problem

This is a training project from an applied AI course. Tareeq Field Services is an invented company, and so are its
people and receipts.

Its technicians pay for fuel, parking, spare parts and meals on the road, and report it in chat messages. One writes
"دفعت 120 بنزين", another sends only a photo, and a third puts three expenses in one message. At the end of the month,
finance types everything into a sheet. It takes days, and some expenses are missed.

Finance asked for two things above all:

- **Never guess an amount**, because people are paid back from these numbers.
- **Never fail silently**, because an earlier tool did, and a week of receipts was lost.

## The solution

A technician writes a message or attaches a photo. Gemini reads it and returns structured data, Python decides what is
certain enough to save, and finance sees the result on a second page.

| In Arabic, with three expenses in one message | When the service is down |
|---|---|
| ![Arabic chat: two expenses are saved and the third is asked about](docs/chat-arabic.png) | ![The app says that the expense is not saved and offers to try again](docs/failure.png) |

![The page for finance, with filters, totals and messages that need attention](docs/saved-expenses.png)

*The page for finance. A message that couldn't be read stays at the top until someone handles it. The last three
screenshots show invented sample data with prepared answers instead of the live model.*

**Built with** Python, Streamlit, Pydantic, httpx, SQLite and the Gemini API.

## Run it

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and a free Gemini API key from
https://aistudio.google.com/apikey.

```
git clone <the address of this repository>
cd expense-chat
uv sync
cp .env.example .env
```

Open `.env` and paste your key after `LLM_API_KEY=`. Then start the app:

```
uv run streamlit run chat.py
```

The browser opens http://localhost:8501. Write a name on the left, then send a message. The page **Saved expenses** is
in the same menu. After a change in `.env`, stop the app with Ctrl+C and start it again.

Two checks:

```
uv run pytest           # the app's own rules, without a key or internet
uv run try_model.py     # seven example messages with the real model, about 8 calls
```

With `gemini-3.5-flash-lite`, all seven examples came out as expected on 29 December 2026.

## How a message becomes an expense

```mermaid
flowchart TD
    A[Technician sends text or a photo] --> B[(Store the message and photos)]
    B --> C[Gemini reads it and returns JSON]
    C -->|no answer after 4 tries| F[Say clearly: NOT saved]
    F -->|Try again| C
    C --> D{Does it fit the schema?}
    D -->|no: send the error back once| C
    D -->|still no| F
    D -->|yes| E{Is the amount certain?}
    E -->|yes| G[(Save the expense)]
    E -->|no| H[Ask the technician]
    H -->|the answer is a new message| A
    G --> I[Finance sees it on the second page]
    F --> I
```

1. `chat.py` stores the message and its photos first (`storage.py`). A failure after this can't lose them.
2. `reader.py` sends the text, the photos and any open questions to the model. `llm.py` makes the call.
3. The model answers with JSON in the shape of `Reading` in `models.py`, and Pydantic checks it. A wrong answer goes
   back to the model once, together with the error.
4. `question_about` in `reader.py` decides if the amount is certain. If it is, the expense is saved. If not, it is
   stored as `waiting` with an empty amount, and the app asks.
5. The technician's answer goes to the model together with the open question, and completes that expense.

## Put a demo online

On [Streamlit Community Cloud](https://share.streamlit.io), choose this repository and `chat.py`, and paste this under
**Advanced settings > Secrets**:

```
LLM_API_KEY = "your key"
DEMO_MODE = "1"
```

`DEMO_MODE` (in `demo.py`) gives every visitor their own expenses, because the app has no login. The files on that
service are deleted when the app restarts. That is fine for a demo, but not for real receipts: those need a hosted
database and a login.

## Never guess an amount

- The model must say if the amount is clear, and copy the characters that show it.
- Python checks this. An amount from a text must be written there in digits (`120` or `١٢٠`), otherwise the app asks
  "I understood 120 EGP. Is that right?". An amount from a photo must match the characters the model copied.
- Clear expenses in a message are saved even if another one in it is unclear.
- The database refuses a saved expense without an amount.
- A photo that is already saved isn't saved again, so nobody is paid twice for it.

## When something goes wrong

| Problem | What happens |
|---|---|
| Too many calls (429), service down (5xx), timeout, no network | 4 tries with growing waits, then a clear message |
| Wrong or missing key, wrong model name | No more tries, because they can't help. A clear message |
| The answer doesn't fit the schema | One more try with the error, then a clear message |
| A photo that can't be opened | The app asks for a new one |
| The app or computer stops in the middle | The message is kept and marked as not saved |

Every failed message has a **Try again** button, and finance sees it under "Messages that need attention".

## What is saved

Technician, date, category, description, vendor, amount, currency, status, the original message and the photo.
Without a date, the app uses the day of the message and says so. Everything is in the folder `data/`: a SQLite
database and the photos. The CSV download opens in Excel.

## Limits

- There is no login. A technician types a name, and both pages are open to everyone who can open the app.
- The model can misread a photo and still be sure. The reply shows every saved amount, so the technician can check it.
- A technician can't change a saved expense. The request goes to finance, who can cancel the expense.
- On Gemini's free tier, Google may use what you send to improve its products. Use invented receipts there.
