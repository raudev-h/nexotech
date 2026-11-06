import logging
import os

import asyncpg
from fastapi import APIRouter, HTTPException

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health():
    return {"status": "funcionando"}


@router.get("/db")
async def health_db():
    conn = None
    try:
        conn = await asyncpg.connect(os.environ["DATABASE_URL"], timeout=5)
        await conn.fetchval("SELECT 1")
        return {"db": "ok"}
    except Exception:
        logger.exception("Fallo el chequeo de la base de datos")
        raise HTTPException(status_code=503, detail="DB no disponible")
    finally:
        if conn is not None:
            await conn.close()
