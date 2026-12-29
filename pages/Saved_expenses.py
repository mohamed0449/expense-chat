"""The page for finance: what was saved, what is still open, and a download."""

import logging

import pandas as pd
import streamlit as st

import demo
import storage

st.set_page_config(page_title="Saved expenses", page_icon="📋", layout="wide")
st.title("Saved expenses")
demo.start_page()

try:
    expenses = pd.DataFrame(storage.all_expenses())
    messages = storage.open_messages()
except Exception:
    logging.exception("the database can't be read")
    st.error("The saved expenses can't be read right now. Details are in the terminal.")
    st.stop()

# What still needs a person comes first, so that nothing is missed.
if messages:
    with st.expander(f"⚠️ Messages that need attention, not in the totals: {len(messages)}", expanded=True):
        for message in messages:
            reason = "wants a change" if message["status"] == "change_requested" else "could not be read"
            left, right = st.columns([4, 1])
            left.text(f"{message['sent_at']}  {message['technician']} ({reason}): {message['text'] or 'photo only'}")
            for photo in message["photos"]:
                left.caption(f"Photo: data/photos/{photo}")
            if right.button("Handled", key=f"handled-{message['id']}"):
                storage.mark_handled(message["id"])
                st.rerun()

if expenses.empty:
    st.info("Nothing has been saved yet.")
    st.stop()

expenses["month"] = expenses["expense_date"].str[:7]
first, second, third = st.columns(3)
month = first.selectbox("Month", ["All", *sorted(expenses["month"].unique(), reverse=True)])
technician = second.selectbox("Technician", ["All", *sorted(expenses["technician"].unique())])
status = third.selectbox("Status", ["saved", "waiting", "cancelled", "All"])

shown = expenses
if month != "All":
    shown = shown[shown["month"] == month]
if technician != "All":
    shown = shown[shown["technician"] == technician]

saved = shown[shown["status"] == "saved"]
totals = saved.groupby("currency")["amount"].sum()     # currencies are never added together
boxes = st.columns(len(totals) + 2)
boxes[0].metric("Saved expenses", len(saved))
boxes[1].metric("Waiting for an answer", int((shown["status"] == "waiting").sum()))
for box, (currency, total) in zip(boxes[2:], totals.items()):
    box.metric(f"Total {currency}", f"{total:,.2f}")

if status != "All":
    shown = shown[shown["status"] == status]
columns = ["id", "technician", "expense_date", "category", "description", "vendor",
           "amount", "currency", "status", "question", "message", "sent_at"]
table = shown[columns].reset_index(drop=True)

st.caption("Tick a row to see its receipt.")
picked = st.dataframe(
    table, hide_index=True, on_select="rerun", selection_mode="single-row",
    column_config={"amount": st.column_config.NumberColumn(format="%.2f")},
)
# utf-8-sig lets Excel show Arabic correctly.
st.download_button("Download as CSV", table.to_csv(index=False).encode("utf-8-sig"), "expenses.csv", "text/csv")

if picked.selection.rows and picked.selection.rows[0] < len(shown):
    expense = shown.iloc[picked.selection.rows[0]]
    st.subheader(f"Expense {expense['id']}")
    st.text(f"Message: {expense['message'] or 'photo only'}")
    for photo in expense["photos"]:
        try:
            st.image(storage.photo_path(photo).read_bytes(), width=350)
        except Exception:
            st.warning(f"This photo can't be shown: data/photos/{photo}")
    if expense["status"] != "cancelled" and st.button("Cancel this expense"):
        storage.cancel_expense(int(expense["id"]))
        st.rerun()
