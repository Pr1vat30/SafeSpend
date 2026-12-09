"""Reusable FastAPI dependencies (typed with `Annotated`)."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.database import get_db

# scope="function": the session is committed when the endpoint returns, before the response is
# sent and before the background tasks run. Otherwise `refresh_user_alerts` (RF_CG_3) would read
# the data as it was before the change and miss the alerts it causes.
DbSession = Annotated[AsyncSession, Depends(get_db, scope="function")]
