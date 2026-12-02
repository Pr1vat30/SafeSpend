"""OCR route (RF_TRA_5): reads an uploaded receipt or invoice and returns the prefilled form.

Nothing is saved: the client sends the confirmed form to POST /transactions with origin 'ocr'.
"""

import asyncio

from fastapi import APIRouter, File, UploadFile

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.ocr_schema import ReceiptData
from app.service.transaction import messages
from app.service.transaction.ocr_service import MAX_UPLOAD_BYTES, extract_receipt_data

router = APIRouter(prefix=messages.OCR_PREFIX, tags=[messages.TRANSACTION_TAG])


@router.post("", response_model=APIResponse[ReceiptData])
async def extract_receipt(_user_id: CurrentUserId, file: UploadFile = File(...)):
    """Amount, date, merchant and suggested category of a JPG, PNG or one-page PDF (max 10 MB).
    Fields below the confidence threshold are empty and listed in `fields_to_check`."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    receipt = await asyncio.to_thread(extract_receipt_data, data)
    return APIResponse.ok(receipt)
