"""OCR DTO (RF_TRA_5): data extracted from a receipt or invoice, shown before saving."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

OcrField = Literal["amount", "transaction_date", "description"]


class ReceiptData(BaseModel):
    """Prefilled values of the transaction form (SDD 4.3, extractReceiptData).

    A field whose words have a mean confidence below OCR_MIN_CONFIDENCE is left empty and listed
    in `fields_to_check`, so the form highlights it for manual input. Nothing is saved: the
    transaction is created only when the user confirms the form (origin 'ocr').
    """

    type: Literal["expense"] = "expense"
    amount: Decimal | None = None
    transaction_date: date | None = None
    description: str | None = Field(default=None, max_length=140)  # merchant
    suggested_category_name: str
    confidence: float  # mean confidence of every recognized word
    fields_to_check: list[OcrField] = []
