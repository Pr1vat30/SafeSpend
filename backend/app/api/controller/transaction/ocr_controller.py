"""OCR route (RF_TRA_5): reads an uploaded receipt or invoice and returns the prefilled form.

Nothing is saved: the client sends the confirmed form to POST /transactions with origin 'ocr'.
"""

import asyncio

from fastapi import APIRouter, File, UploadFile

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.ocr_schema import ReceiptData
from app.core.openapi import error_responses
from app.service.transaction import messages
from app.service.transaction.ocr_service import MAX_UPLOAD_BYTES, OcrService

router = APIRouter(prefix=messages.OCR_PREFIX, tags=[messages.TRANSACTION_TAG])


@router.post(
    "",
    response_model=APIResponse[ReceiptData],
    responses=error_responses({400: "File non supportato o illeggibile"}),
)
async def extract_receipt(_user_id: CurrentUserId, file: UploadFile = File(...)):
    """Precompila il modulo della transazione da uno scontrino o una fattura (RF_TRA_5): importo,
    data, esercente e categoria suggerita da un JPG, PNG o PDF di una pagina (max 10 MB). I campi
    letti con confidenza inferiore alla soglia restano vuoti e sono elencati in
    `fields_to_check`. Non salva nulla: la transazione si crea con POST /transactions e origin
    `ocr` dopo la conferma.

    400 file non supportato o nessun testo riconosciuto."""
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    receipt = await asyncio.to_thread(OcrService.extract_receipt_data, data)
    return APIResponse.ok(receipt)
