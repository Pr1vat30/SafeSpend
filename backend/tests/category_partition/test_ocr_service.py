"""Unit test of OcrService and receipt parsing designed with Category Partition.

SS3 - Estrazione dati da scontrino o fattura (RF_TRA_5, RNF_IM_3, RNF_PR_3).
Tesseract and Poppler are not invoked: file checks, boundary conditions and per-field confidence
filtering (`build_receipt_data`, `parse_*`, `suggest_category`) are tested in isolation.

Categories and choices:
- extract_receipt_data payload: empty [error], >10 MB [error], unsupported magic bytes [error],
  multipage PDF [error].
- build_receipt_data: lines empty [error], confidence per field (>=60.0 bound accepted, <60.0
  left empty and listed in fields_to_check), missing fields.
- Parsing helpers: amount (total keyword vs subtotal, thousands separator, max fallback),
  date (future skipped, == today bound accepted), merchant (letters >=3, >140 chars truncated),
  category keywords fallback ('Altro').
"""

from datetime import date
from decimal import Decimal

import pytest

from app.core.exceptions import AppException
from app.service.transaction import messages as msg
from app.service.transaction import ocr_service
from app.service.transaction.ocr_service import (
    MAX_UPLOAD_BYTES,
    OcrService,
    build_receipt_data,
    parse_amount,
    parse_date,
    parse_merchant,
    suggest_category,
)

TODAY = date(2026, 12, 6)
MIN_CONF = 60.0


class TestOcrFileValidation:
    """Category Partition on upload validation in OcrService (TF01-TF05)."""

    def test_empty_or_oversized_or_unsupported_bytes_rejected(self):
        # TF01 [error]: empty payload
        with pytest.raises(AppException, match=msg.OCR_UNSUPPORTED_FILE):
            OcrService.extract_receipt_data(b"")

        # TF02 [error]: > 10 MB
        with pytest.raises(AppException, match=msg.OCR_UNSUPPORTED_FILE):
            OcrService.extract_receipt_data(b"\x89PNG\r\n\x1a\n" + b"0" * MAX_UPLOAD_BYTES)

        # TF03 [error]: unsupported text file
        with pytest.raises(AppException, match=msg.OCR_UNSUPPORTED_FILE):
            OcrService.extract_receipt_data(b"Scontrino testale in txt")

    def test_multipage_pdf_rejected(self, monkeypatch):
        # TF04 [error]: PDF with Pages != 1
        monkeypatch.setattr(ocr_service, "pdfinfo_from_bytes", lambda _data: {"Pages": 2})
        with pytest.raises(AppException, match=msg.OCR_UNSUPPORTED_FILE):
            OcrService.extract_receipt_data(b"%PDF-1.4 fake multipage content")

    def test_empty_recognized_lines_raises_unreadable(self):
        # TF05 [error]: no text recognized at all
        with pytest.raises(AppException, match=msg.OCR_UNREADABLE):
            build_receipt_data([], [], 0.0, TODAY, MIN_CONF)


class TestOcrConfidenceAndParsing:
    """Category Partition on confidence gating and parsing helpers (TF06-TF14)."""

    def test_all_fields_prefilled_at_threshold_boundary(self):
        # TF06 & TF07 [bound]: line confidence == 60.0 is accepted
        lines = ["CONAD SUPERSTORE", "06/12/2026", "TOTALE EURO 42,80"]
        confs = [60.0, 60.0, 60.0]

        draft = build_receipt_data(lines, confs, 60.0, TODAY, MIN_CONF)
        assert draft.type == "expense"
        assert draft.description == "CONAD SUPERSTORE"
        assert draft.transaction_date == TODAY
        assert draft.amount == Decimal("42.80")
        assert draft.suggested_category_name == "Alimentari"
        assert draft.fields_to_check == []

    def test_below_threshold_left_empty_and_flagged(self):
        # TF07 [bound]: 59.9 < 60.0 -> None and added to fields_to_check
        lines = ["FARMACIA CENTRALE", "05/12/2026", "TOTALE 19,90"]
        confs = [85.0, 59.9, 92.0]

        draft = build_receipt_data(lines, confs, 79.0, TODAY, MIN_CONF)
        assert draft.description == "FARMACIA CENTRALE"
        assert draft.transaction_date is None
        assert draft.amount == Decimal("19.90")
        assert draft.suggested_category_name == "Salute"
        assert draft.fields_to_check == ["transaction_date"]

    def test_missing_or_future_fields_flagged(self):
        # TF08: only merchant recognized, missing amount & future date
        lines = ["NEGOZIO TEST", "25/12/2026"]
        confs = [88.0, 88.0]

        draft = build_receipt_data(lines, confs, 88.0, TODAY, MIN_CONF)
        assert draft.amount is None
        assert draft.transaction_date is None
        assert draft.description == "NEGOZIO TEST"
        assert draft.fields_to_check == ["amount", "transaction_date"]

    def test_parse_amount_rules(self):
        # TF09: ignores subtotale and takes totale
        assert parse_amount(["SUBTOTALE 20,00", "TOTALE EURO 18,50"]) == Decimal("18.50")
        # TF10: Italian thousands separator
        assert parse_amount(["IMPORTO 1.250,90"]) == Decimal("1250.90")
        # TF11: fallback to max without keyword
        assert parse_amount(["Articolo A 4,20", "Articolo B 11,40"]) == Decimal("11.40")

    def test_parse_date_future_vs_today_bound(self):
        # TF12: skips future date and picks valid date == today
        assert parse_date(["10/12/2026", "06/12/2026"], TODAY) == TODAY
        assert parse_date(["10/12/2026"], TODAY) is None

    def test_parse_merchant_and_category_suggestion(self):
        # TF13: skips numeric header and truncates >140 chars
        long_merchant = "PANIFICIO " + "X" * 160
        parsed = parse_merchant(["12345", long_merchant])
        assert parsed is not None
        assert len(parsed) == 140

        # TF14: keyword match vs fallback 'Altro'
        assert suggest_category("RICEVUTA BENZINA AUTOSTRADE") == "Trasporti"
        assert suggest_category("FATTURA SERVIZIO GENERICO") == "Altro"
