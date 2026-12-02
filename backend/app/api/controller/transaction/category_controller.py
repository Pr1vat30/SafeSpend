"""Category routes (RF_TRA_6): HTTP layer only, business rules live in `CategoryService`."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.controller.transaction.dependencies import CurrentUserId
from app.api.dto.common.response import APIResponse
from app.api.dto.transaction.category_schema import (
    CategoryCreate,
    CategoryDeleted,
    CategoryRead,
    CategoryUpdate,
)
from app.core.dependencies import DbSession
from app.dao.transaction.category_dao import CategoryDAO
from app.service.transaction import messages
from app.service.transaction.category_service import CategoryService

router = APIRouter(prefix=messages.CATEGORY_PREFIX, tags=[messages.CATEGORY_TAG])


def get_category_service(db: DbSession) -> CategoryService:
    return CategoryService(CategoryDAO(db))


Service = Annotated[CategoryService, Depends(get_category_service)]


@router.get("", response_model=APIResponse[list[CategoryRead]])
async def list_categories(service: Service, user_id: CurrentUserId):
    """Categorie predefinite e personali dell'utente (RF_TRA_6)."""
    categories = await service.list_categories(user_id)
    return APIResponse.ok([CategoryRead.model_validate(c) for c in categories])


@router.post("", response_model=APIResponse[CategoryRead], status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryCreate, service: Service, user_id: CurrentUserId):
    """Crea una categoria personale di entrata, uscita o entrambe (RF_TRA_6).

    409 se esiste già una categoria con lo stesso nome; 422 nome vuoto o tipo non valido.
    """
    category = await service.create_category(user_id, payload.name, payload.type)
    return APIResponse.ok(CategoryRead.model_validate(category), messages.CATEGORY_CREATED)


@router.put("/{category_id}", response_model=APIResponse[CategoryRead])
async def rename_category(
    category_id: int, payload: CategoryUpdate, service: Service, user_id: CurrentUserId
):
    """Rinomina una categoria personale dell'utente (RF_TRA_6). Le categorie predefinite non sono
    modificabili.

    403 categoria predefinita; 404 categoria inesistente o di un altro utente; 409 nome già
    usato.
    """
    category = await service.rename_category(user_id, category_id, payload.name)
    return APIResponse.ok(CategoryRead.model_validate(category), messages.CATEGORY_RENAMED)


@router.delete("/{category_id}", response_model=APIResponse[CategoryDeleted])
async def delete_category(category_id: int, service: Service, user_id: CurrentUserId):
    """Elimina una categoria personale: le sue transazioni passano ad «Altro» (RF_TRA_6)."""
    reassigned = await service.delete_category(user_id, category_id)
    body = CategoryDeleted(reassigned_transactions=reassigned)
    return APIResponse.ok(body, messages.CATEGORY_DELETED)
