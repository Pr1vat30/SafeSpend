"""Unit test of CategoryService and Category DTOs designed with Category Partition.

SS3 - Gestione Categorie (RF_TRA_6).
The DAO is a test stub (`create_autospec`); no database connection is used.

Categories and choices:
- CategoryCreate/Update validation: name (blank/whitespace [error], >100 chars [error],
  padded <=100 bound), type (income/expense/both).
- create_category: name clash (same type [error], 'both' type [error], opposite type valid).
- rename_category: visibility (missing/other user [error]), is_default (True [error], False),
  duplicate name (other id [error], self exclude_id valid).
- delete_category: references in planning tables (>0 [error], (0, 0)), fallback 'Altro'
  (missing [error], present -> reassigns both income and expense counts).
"""

from unittest.mock import create_autospec

import pytest
from pydantic import ValidationError

from app.api.dto.transaction.category_schema import CategoryCreate, CategoryUpdate
from app.core.exceptions import AppException, ConflictError, NotFoundError
from app.dao.transaction.category_dao import CategoryDAO
from app.models.transaction.category_model import Category
from app.service.transaction import messages as msg
from app.service.transaction.category_service import CategoryService
from app.service.transaction.exceptions import ForbiddenError

USER_ID = 10


def make_cat(*, cid: int = 10, name: str = "Viaggi", ctype: str = "expense", default: bool = False):
    return Category(
        id_category=cid,
        id_user=None if default else USER_ID,
        name=name,
        type=ctype,
        is_default=default,
    )


def make_service():
    dao = create_autospec(CategoryDAO, instance=True)
    return CategoryService(dao), dao


class TestCategoryDTOValidation:
    """Category Partition on CategoryCreate / CategoryUpdate (TF01-TF03)."""

    @pytest.mark.parametrize("bad_name", ["", "   ", "x" * 101])
    def test_blank_or_too_long_name_rejected(self, bad_name: str):
        # TF01 [error] (blank), TF02 [error] (>100 chars)
        with pytest.raises(ValidationError):
            CategoryCreate(name=bad_name, type="expense")
        with pytest.raises(ValidationError):
            CategoryUpdate(name=bad_name)

    def test_padded_max_length_name_trimmed(self):
        # TF03 [bound]: len 100 trimmed
        dto = CategoryCreate(name=f"  {'a' * 96}  ", type="both")
        assert dto.name == "a" * 96
        assert dto.type == "both"


class TestCategoryService:
    """Category Partition on CategoryService operations (TF04-TF12)."""

    async def test_create_duplicate_same_type_rejected(self):
        # TF04 [error]
        service, dao = make_service()
        dao.find_by_name.return_value = [make_cat(cid=20, name="Viaggi", ctype="expense")]

        with pytest.raises(ConflictError, match=msg.CATEGORY_DUPLICATE):
            await service.create_category(USER_ID, "viaggi", "expense")

    async def test_create_duplicate_against_both_rejected(self):
        # TF05 [error]
        service, dao = make_service()
        dao.find_by_name.return_value = [make_cat(cid=20, name="Varie", ctype="both")]

        with pytest.raises(ConflictError, match=msg.CATEGORY_DUPLICATE):
            await service.create_category(USER_ID, "Varie", "income")

    async def test_create_same_name_opposite_type_allowed(self):
        # TF06
        service, dao = make_service()
        dao.find_by_name.return_value = [make_cat(cid=20, name="Rimborsi", ctype="expense")]
        expected = make_cat(cid=21, name="Rimborsi", ctype="income")
        dao.create.return_value = expected

        created = await service.create_category(USER_ID, "Rimborsi", "income")
        assert created is expected

    async def test_rename_missing_category_raises_not_found(self):
        # TF07 [error]
        service, dao = make_service()
        dao.get_visible.return_value = None

        with pytest.raises(NotFoundError, match=msg.CATEGORY_NOT_FOUND):
            await service.rename_category(USER_ID, 999, "Nuovo nome")

    async def test_rename_default_category_forbidden(self):
        # TF08 [error]
        service, dao = make_service()
        dao.get_visible.return_value = make_cat(cid=1, name="Alimentari", default=True)

        with pytest.raises(ForbiddenError, match=msg.CATEGORY_DEFAULT_PROTECTED):
            await service.rename_category(USER_ID, 1, "Cibo")

    async def test_rename_keeps_same_name_via_exclude_id(self):
        # TF09
        service, dao = make_service()
        cat = make_cat(cid=10, name="Viaggi", ctype="expense")
        dao.get_visible.return_value = cat
        dao.find_by_name.return_value = [cat]
        dao.rename.return_value = cat

        renamed = await service.rename_category(USER_ID, 10, "Viaggi")
        assert renamed is cat
        dao.rename.assert_awaited_once_with(cat, "Viaggi")

    async def test_delete_category_referenced_by_planning_rejected(self):
        # TF10 [error]
        service, dao = make_service()
        dao.get_visible.return_value = make_cat(cid=10, name="Affitto")
        dao.count_references.return_value = (1, 2)

        with pytest.raises(
            ConflictError, match="1 regola ricorrente e da 2 transazioni pianificate"
        ):
            await service.delete_category(USER_ID, 10)
        dao.delete.assert_not_called()

    async def test_delete_category_missing_fallback_altro_raises(self):
        # TF11 [error]
        service, dao = make_service()
        dao.get_visible.return_value = make_cat(cid=10, name="Extra")
        dao.count_references.return_value = (0, 0)
        dao.get_default.return_value = None

        with pytest.raises(AppException, match=msg.CATEGORY_FALLBACK_MISSING):
            await service.delete_category(USER_ID, 10)

    async def test_delete_category_reassigns_both_types_and_deletes(self):
        # TF12
        service, dao = make_service()
        cat = make_cat(cid=10, name="Mista", ctype="both")
        altro_in = make_cat(cid=2, name="Altro", ctype="income", default=True)
        altro_out = make_cat(cid=3, name="Altro", ctype="expense", default=True)
        dao.get_visible.return_value = cat
        dao.count_references.return_value = (0, 0)
        dao.get_default.side_effect = [altro_in, altro_out]
        dao.reassign_transactions.side_effect = [2, 5]

        reassigned = await service.delete_category(USER_ID, 10)
        assert reassigned == 7
        dao.delete.assert_awaited_once_with(cat)
