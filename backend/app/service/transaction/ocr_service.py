"""Stateless OCR extraction for receipts and invoices (`RF_TRA_5`, `RNF_IM_3`, `RNF_PR_3`)."""

import io
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal

import pytesseract
from pdf2image import convert_from_bytes, pdfinfo_from_bytes
from PIL import Image

from app.api.dto.transaction.ocr_schema import OcrDraft
from app.core.exceptions import AppException
from app.service.profile.profile_service import today_rome
from app.service.transaction import messages

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MIN_CONFIDENCE = 60.0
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
    all_amounts: list[Decimal] = []
    total_candidates: list[Decimal] = []

    for line in lines:
        line_amounts = []
        for match in AMOUNT_RE.finditer(line):
            integer_part = match.group(1).replace(".", "")
            value = Decimal(f"{integer_part}.{match.group(2)}")
            if Decimal("0") < value < _MAX_AMOUNT:
                line_amounts.append(value)

        if not line_amounts:
            continue

        all_amounts.extend(line_amounts)
        lowered = line.lower()
        if any(keyword in lowered for keyword in TOTAL_KEYWORDS) and "subtotale" not in lowered:
            total_candidates.append(line_amounts[-1])

    if total_candidates:
        return total_candidates[-1]
    return max(all_amounts) if all_amounts else None


def parse_date(lines: list[str], today: date) -> date | None:
    """Return the first valid date not in the future (`<= today`), or `None`."""
    for line in lines:
        for match in DATE_RE.finditer(line):
            day_s, month_s, year_s = match.groups()
            year = int(year_s) + (2000 if len(year_s) == 2 else 0)
            try:
                candidate = date(year, int(month_s), int(day_s))
            except ValueError:
                continue
            if candidate <= today:
                return candidate
    return None


def parse_merchant(lines: list[str]) -> str | None:
    """Return the first line containing at least 3 letters, trimmed to 140 chars."""
    for line in lines:
        cleaned = line.strip()
        if sum(1 for ch in cleaned if ch.isalpha()) >= 3:
            return cleaned[:140]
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


def _ocr(image: Image.Image) -> tuple[list[str], float]:
    """Run Italian Tesseract OCR and group recognized words into lines with mean confidence."""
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
    confidences: list[float] = []

    for i, raw_text in enumerate(raw["text"]):
        text = raw_text.strip()
        conf = float(raw["conf"][i])
        if not text or conf < 0:
            continue
        key = (raw["block_num"][i], raw["par_num"][i], raw["line_num"][i])
        grouped[key].append(text)
        confidences.append(conf)

    lines = [" ".join(words) for words in grouped.values()]
    mean_confidence = sum(confidences) / len(confidences) if confidences else 0.0
    return lines, mean_confidence


def extract_draft(data: bytes) -> OcrDraft:
    """Validate uploaded bytes, run OCR and return a non-persisted `OcrDraft`."""
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise AppException(messages.OCR_UNSUPPORTED_FILE)

    image = _load_image(data)
    lines, confidence = _ocr(image)

    amount = parse_amount(lines)
    transaction_date = parse_date(lines, today_rome())
    description = parse_merchant(lines)
    suggested_category_name = suggest_category("\n".join(lines))

    if confidence < MIN_CONFIDENCE or amount is None or transaction_date is None:
        raise AppException(messages.OCR_UNREADABLE)

    return OcrDraft(
        amount=amount,
        transaction_date=transaction_date,
        description=description,
        suggested_category_name=suggested_category_name,
        confidence=round(confidence, 1),
    )
