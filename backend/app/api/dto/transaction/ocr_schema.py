"""OCR draft DTO returned after parsing a receipt or invoice."""

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class OcrDraft(BaseModel):
    """Extracted receipt fields presented to the user before saving."""

    type: str = "expense"
    amount: Decimal
    transaction_date: date
    description: str | None = Field(default=None, max_length=140)
    suggested_category_name: str
    confidence: float
