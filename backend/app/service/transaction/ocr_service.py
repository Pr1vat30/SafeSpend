"""OCR of receipts and invoices (RF_TRA_5, RNF_IM_3, RNF_PR_3): the OCREngine of the RAD.

Tesseract 5 (Italian) runs on the backend, PDFs are converted with Poppler, and amount, date and
merchant are found with rules on the recognized lines. As in the SDD (4.3), every field has its
own confidence, the mean of the words of its line: below OCR_MIN_CONFIDENCE the field is left
empty and flagged for manual input. Nothing is stored: the uploaded bytes live only in memory
during the request and the transaction is saved only after the user confirms the form.
"""

import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytesseract
from pdf2image import convert_from_bytes, pdfinfo_from_bytes
from PIL import Image

from app.api.dto.transaction.ocr_schema import OcrField, ReceiptData
from app.config.settings import settings
from app.core.exceptions import AppException
from app.service.profile.profile_service import today_rome
from app.service.transaction import messages

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
OCR_TIMEOUT_SECONDS = 15

AMOUNT_RE = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d+),(\d{2})(?!\d)")
DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")
TOTAL_KEYWORDS = ("totale", "importo", "da pagare")
CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Alimentari": (
        "supermercato",
        "conad",
        "coop",
        "esselunga",
        "carrefour",
        "lidl",
        "eurospin",
        "pizzeria",
        "ristorante",
        "panificio",
    ),
    "Salute": ("farmacia", "parafarmacia"),
    "Trasporti": ("carburante", "benzina", "trenitalia", "italo", "taxi", "autostrade"),
    "Casa": ("ferramenta", "leroy", "ikea"),
    "Abbigliamento": ("abbigliamento", "zara"),
}
_MAX_AMOUNT = Decimal("10000000000")


def parse_amount(lines: list[str]) -> Decimal | None:
    """Extract the total amount from OCR lines, falling back to the largest amount."""
    found = find_amount(lines)
    return found[0] if found else None


def find_amount(lines: list[str]) -> tuple[Decimal, int] | None:
    """Total amount and index of its line: the last line with a total keyword, else the largest
    amount on the receipt."""
    all_amounts: list[tuple[Decimal, int]] = []
    total_candidates: list[tuple[Decimal, int]] = []

    for index, line in enumerate(lines):
        line_amounts = []
        for match in AMOUNT_RE.finditer(line):
            integer_part = match.group(1).replace(".", "")
            value = Decimal(f"{integer_part}.{match.group(2)}")
            if Decimal("0") < value < _MAX_AMOUNT:
                line_amounts.append(value)

        if not line_amounts:
            continue

        all_amounts.extend((amount, index) for amount in line_amounts)
        lowered = line.lower()
        if any(keyword in lowered for keyword in TOTAL_KEYWORDS) and "subtotale" not in lowered:
            total_candidates.append((line_amounts[-1], index))

    if total_candidates:
        return total_candidates[-1]
    return max(all_amounts, key=lambda found: found[0]) if all_amounts else None


def parse_date(lines: list[str], today: date) -> date | None:
    """Return the first valid date not in the future (`<= today`), or `None`."""
    found = find_date(lines, today)
    return found[0] if found else None


def find_date(lines: list[str], today: date) -> tuple[date, int] | None:
    """First valid date not in the future and index of its line."""
    for index, line in enumerate(lines):
        for match in DATE_RE.finditer(line):
            day_s, month_s, year_s = match.groups()
            year = int(year_s) + (2000 if len(year_s) == 2 else 0)
            try:
                candidate = date(year, int(month_s), int(day_s))
            except ValueError:
                continue
            if candidate <= today:
                return candidate, index
    return None


def parse_merchant(lines: list[str]) -> str | None:
    """Return the first line containing at least 3 letters, trimmed to 140 chars."""
    found = find_merchant(lines)
    return found[0] if found else None


def find_merchant(lines: list[str]) -> tuple[str, int] | None:
    """Merchant (first line with at least 3 letters, max 140 chars) and index of its line."""
    for index, line in enumerate(lines):
        cleaned = line.strip()
        if sum(1 for ch in cleaned if ch.isalpha()) >= 3:
            return cleaned[:140], index
    return None


def suggest_category(text: str) -> str:
    """Suggest a default category name from keywords in the extracted text."""
    lowered = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in lowered for keyword in keywords):
            return category
    return "Altro"


def _load_image(data: bytes) -> Image.Image:
    """Validate file magic bytes and decode a single-page PDF, JPEG or PNG into RGB."""
    try:
        if data.startswith(b"%PDF"):
            info = pdfinfo_from_bytes(data)
            if info.get("Pages") != 1:
                raise AppException(messages.OCR_UNSUPPORTED_FILE)
            pages = convert_from_bytes(data, dpi=200, first_page=1, last_page=1)
            return pages[0].convert("RGB")
        if data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
            image = Image.open(io.BytesIO(data))
            image.load()
            return image.convert("RGB")
        raise AppException(messages.OCR_UNSUPPORTED_FILE)
    except AppException:
        raise
    except Exception as exc:
        raise AppException(messages.OCR_UNREADABLE) from exc


def _ocr(image: Image.Image) -> tuple[list[str], list[float], float]:
    """Run Italian Tesseract OCR: recognized lines, mean confidence of each line, and mean
    confidence of every word."""
    try:
        raw = pytesseract.image_to_data(
            image,
            lang="ita",
            output_type=pytesseract.Output.DICT,
            timeout=OCR_TIMEOUT_SECONDS,
        )
    except pytesseract.TesseractNotFoundError:
        raise
    except (pytesseract.TesseractError, RuntimeError) as exc:
        raise AppException(messages.OCR_UNREADABLE) from exc

    grouped: dict[tuple[int, int, int], list[str]] = defaultdict(list)
    line_confidences: dict[tuple[int, int, int], list[float]] = defaultdict(list)
    confidences: list[float] = []

    for i, raw_text in enumerate(raw["text"]):
        text = raw_text.strip()
        conf = float(raw["conf"][i])
        if not text or conf < 0:
            continue
        key = (raw["block_num"][i], raw["par_num"][i], raw["line_num"][i])
        grouped[key].append(text)
        line_confidences[key].append(conf)
        confidences.append(conf)

    lines = [" ".join(words) for words in grouped.values()]
    per_line = [sum(c) / len(c) for c in line_confidences.values()]
    mean_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    return lines, per_line, mean_confidence


def build_receipt_data(
    lines: list[str],
    line_confidences: list[float],
    confidence: float,
    today: date,
    min_confidence: float,
) -> ReceiptData:
    """Prefill each field only if its line is recognized with enough confidence (SDD 4.3)."""
    if not lines:
        raise AppException(messages.OCR_UNREADABLE)

    to_check: list[OcrField] = []

    def reliable(found, field: OcrField):
        if found is None or line_confidences[found[1]] < min_confidence:
            to_check.append(field)
            return None
        return found[0]

    amount = reliable(find_amount(lines), "amount")
    transaction_date = reliable(find_date(lines, today), "transaction_date")
    description = reliable(find_merchant(lines), "description")
    return ReceiptData(
        amount=amount,
        transaction_date=transaction_date,
        description=description,
        suggested_category_name=suggest_category("\n".join(lines)),
        confidence=round(confidence, 1),
        fields_to_check=to_check,
    )


def extract_receipt_data(data: bytes) -> ReceiptData:
    """SDD 4.3 extractReceiptData: validate the upload, run OCR and return the prefilled data.

    400 for an unsupported file (not JPG, PNG or a one-page PDF, or over 10 MB) or when no text
    is recognized at all.
    """
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise AppException(messages.OCR_UNSUPPORTED_FILE)

    image = _load_image(data)
    lines, line_confidences, confidence = _ocr(image)
    return build_receipt_data(
        lines, line_confidences, confidence, today_rome(), settings.OCR_MIN_CONFIDENCE
    )


class OcrService:
    """OcrService (SS3, RF_TRA_5): the control class of the OCR, used by the route."""

    @staticmethod
    def extract_receipt_data(data: bytes) -> ReceiptData:
        return extract_receipt_data(data)
