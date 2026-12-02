"""API tests for POST /api/v1/transactions/ocr."""

import io
import shutil
from decimal import Decimal

import pytest
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import text

from app.service.transaction import ocr_service
from app.service.transaction.ocr_service import MAX_UPLOAD_BYTES
from tests.transaction.helpers import headers

URL = "/api/v1/transactions/ocr"


def _tesseract_italian() -> bool:
    """Tesseract with the Italian language (installed in Docker and in the CI, RNF_IM_3)."""
    if shutil.which("tesseract") is None:
        return False
    import pytesseract

    return "ita" in pytesseract.get_languages(config="")


def _make_receipt_png() -> bytes:
    image = Image.new("RGB", (1000, 450), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    draw.text((50, 50), "SUPERMERCATO ROSSI", fill="black", font=font)
    draw.text((50, 160), "11/11/2026", fill="black", font=font)
    draw.text((50, 270), "TOTALE 86,40", fill="black", font=font)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def _make_two_page_pdf() -> bytes:
    pages = [Image.new("RGB", (200, 200), "white"), Image.new("RGB", (200, 200), "white")]
    buf = io.BytesIO()
    pages[0].save(buf, format="PDF", save_all=True, append_images=pages[1:])
    return buf.getvalue()


async def test_ocr_requires_authentication(db_client):
    response = await db_client.post(URL, files={"file": ("receipt.txt", b"hello", "text/plain")})
    assert response.status_code == 401
    assert response.json()["success"] is False


async def test_ocr_rejects_unsupported_txt_file(db_client, user_id):
    response = await db_client.post(
        URL,
        files={"file": ("receipt.txt", b"TOTALE 10,00", "text/plain")},
        headers=headers(user_id),
    )
    assert response.status_code == 400
    assert response.json()["success"] is False


async def test_ocr_rejects_file_larger_than_10_mb(db_client, user_id):
    oversized = b"\x89PNG\r\n\x1a\n" + (b"\x00" * MAX_UPLOAD_BYTES)
    response = await db_client.post(
        URL,
        files={"file": ("huge.png", oversized, "image/png")},
        headers=headers(user_id),
    )
    assert response.status_code == 400
    assert response.json()["success"] is False


@pytest.mark.skipif(shutil.which("pdfinfo") is None, reason="Poppler pdfinfo non disponibile")
async def test_ocr_rejects_two_page_pdf(db_client, user_id):
    response = await db_client.post(
        URL,
        files={"file": ("multi.pdf", _make_two_page_pdf(), "application/pdf")},
        headers=headers(user_id),
    )
    assert response.status_code == 400
    assert response.json()["success"] is False


@pytest.mark.skipif(not _tesseract_italian(), reason="Tesseract con lingua ita non disponibile")
async def test_ocr_extracts_draft_from_png_without_saving_to_db(db_client, db_session, user_id):
    response = await db_client.post(
        URL,
        files={"file": ("receipt.png", _make_receipt_png(), "image/png")},
        headers=headers(user_id),
    )
    assert response.status_code == 200, response.text
    draft = response.json()["data"]
    assert Decimal(str(draft["amount"])) == Decimal("86.40")
    assert draft["transaction_date"] == "2026-11-11"
    assert draft["suggested_category_name"] == "Alimentari"

    count = await db_session.scalar(
        text("SELECT count(*) FROM transaction WHERE id_user = :u"),
        {"u": user_id},
    )
    assert count == 0


async def test_ocr_flags_unreliable_fields_without_saving(
    db_client, db_session, user_id, monkeypatch
):
    """Tesseract simulated: the date line is below the threshold, so only the date is empty."""
    lines = ["SUPERMERCATO ROSSI", "11/11/2026", "TOTALE 86,40"]
    monkeypatch.setattr(ocr_service, "_ocr", lambda _image: (lines, [92.0, 35.0, 88.0], 71.7))

    response = await db_client.post(
        URL,
        files={"file": ("receipt.png", _make_receipt_png(), "image/png")},
        headers=headers(user_id),
    )

    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert (data["amount"], data["transaction_date"]) == ("86.40", None)
    assert data["fields_to_check"] == ["transaction_date"]
    count = await db_session.scalar(
        text("SELECT count(*) FROM transaction WHERE id_user = :u"), {"u": user_id}
    )
    assert count == 0
