"""The shape of the model's answer. The classes go out as a JSON schema and check what comes back."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator


class Expense(BaseModel):
    """One expense found in a message or on a receipt."""

    model_config = ConfigDict(extra="forbid")

    answers_id: int | None = Field(description="The id of the waiting expense this completes. null for a new expense")
    source: Literal["text", "photo"] = Field(description="Where the amount was read")
    amount: float | None = Field(description="The amount paid. null when it is missing or unclear")
    amount_quote: str | None = Field(description="The exact characters that show the amount, copied and not changed")
    amount_is_clear: bool = Field(description="false if there is any doubt about the amount")
    currency: str = Field(description="Three-letter code. EGP unless another currency is stated")
    category: Literal["fuel", "parking", "spare_parts", "meals", "other"]
    description: str = Field(description="What was bought, in a few words")
    vendor: str | None = Field(description="The shop or station, if it is stated")
    expense_date: date | None = Field(description="The day of the payment. null when it isn't stated")
    question: str | None = Field(description="If the amount isn't clear: one short question to the technician")


class Reading(BaseModel):
    """Everything the model found in one message."""

    model_config = ConfigDict(extra="forbid")

    expenses: list[Expense]
    asks_for_change: bool = Field(description="true if the message wants to correct or cancel an expense saved before")

    @field_validator("expenses")
    @classmethod
    def answers_must_be_waiting(cls, expenses: list[Expense], info: ValidationInfo) -> list[Expense]:
        """An answer has to belong to an expense that is waiting, and only one answer to each."""
        waiting_ids = (info.context or {}).get("waiting_ids", set())
        ids = [expense.answers_id for expense in expenses if expense.answers_id is not None]
        if not set(ids) <= waiting_ids or len(ids) != len(set(ids)):
            raise ValueError(f"answers_id must be null or one of {sorted(waiting_ids)}, each used once")
        return expenses
