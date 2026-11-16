import logging

from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.db.session import get_engine

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health():
    return {"status": "funcionando"}


@router.get("/db")
async def health_db():
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
        return {"db": "ok"}
    except Exception:
        logger.exception("Fallo el chequeo de la base de datos")
        raise HTTPException(status_code=503, detail="DB no disponible")
