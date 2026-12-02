"""OCR route: parses an uploaded receipt or invoice into a non-persisted draft."""

import asyncio

from fastapi import APIRouter, File, UploadFile

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.ocr_schema import OcrDraft
from app.service.transaction.ocr_service import MAX_UPLOAD_BYTES, extract_draft

router = APIRouter(prefix="/transactions/ocr", tags=["Transactions"])


@router.post("", response_model=APIResponse[OcrDraft])
async def parse_receipt_draft(_user_id: CurrentUserId, file: UploadFile = File(...)):
    """Extract amount, date, merchant and suggested category without saving anything to the DB."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    draft = await asyncio.to_thread(extract_draft, data)
    return APIResponse.ok(draft)
