"""Unit tests for pure receipt/invoice parsing helpers (no Tesseract required)."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import AppException
from app.service.transaction.ocr_service import (
    build_receipt_data,
    parse_amount,
    parse_date,
    parse_merchant,
    suggest_category,
)

RECEIPT = [
    "SUPERMERCATO ROSSI",
    "Data 11/11/2026",
    "Subtotale 80,00",
    "TOTALE EUR 86,40",
]
TODAY = date(2026, 11, 26)


def test_parse_amount_prefers_total_over_subtotal():
    assert parse_amount(RECEIPT) == Decimal("86.40")


def test_parse_amount_handles_thousands_separator():
    assert parse_amount(["TOTALE 1.234,56"]) == Decimal("1234.56")


def test_parse_amount_falls_back_to_max_without_keyword():
    assert parse_amount(["Pane 2,50", "Latte 12,00"]) == Decimal("12.00")


def test_parse_amount_returns_none_when_missing():
    assert parse_amount(["Nessun importo presente"]) is None


def test_parse_date_accepts_four_and_two_digit_years():
    assert parse_date(RECEIPT, TODAY) == date(2026, 11, 11)
    assert parse_date(["05.03.26"], TODAY) == date(2026, 3, 5)


def test_parse_date_rejects_future_and_invalid_dates():
    assert parse_date(["27/11/2026"], TODAY) is None
    assert parse_date(["31/02/2026"], TODAY) is None


def test_parse_merchant_extracts_first_text_line():
    assert parse_merchant(RECEIPT) == "SUPERMERCATO ROSSI"


def test_suggest_category_matches_keywords_or_falls_back():
    assert suggest_category("\n".join(RECEIPT)) == "Alimentari"
    assert suggest_category("Acquisto generico") == "Altro"


# -- per-field confidence (SDD 4.3, OCR_MIN_CONFIDENCE) -------------------------------------


def test_every_field_prefilled_when_reliable():
    data = build_receipt_data(RECEIPT, [90, 85, 80, 95], 87.5, TODAY, 60)

    assert (data.amount, data.transaction_date, data.description) == (
        Decimal("86.40"),
        date(2026, 11, 11),
        "SUPERMERCATO ROSSI",
    )
    assert data.fields_to_check == []
    assert data.suggested_category_name == "Alimentari"


def test_field_below_threshold_is_left_empty_and_flagged():
    # The total line is blurred (40 < 60): the other fields are still prefilled
    data = build_receipt_data(RECEIPT, [90, 85, 80, 40], 73.8, TODAY, 60)

    assert data.amount is None
    assert data.transaction_date == date(2026, 11, 11)
    assert data.fields_to_check == ["amount"]


def test_missing_fields_are_flagged_too():
    data = build_receipt_data(["SUPERMERCATO ROSSI"], [90], 90, TODAY, 60)

    assert data.fields_to_check == ["amount", "transaction_date"]


def test_no_text_recognized_is_unreadable():
    with pytest.raises(AppException):
        build_receipt_data([], [], 0, TODAY, 60)
