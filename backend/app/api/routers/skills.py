from fastapi import APIRouter

from app.api.dependencies import SessionDep
from app.schemas.common import error_responses
from app.schemas.skills import SkillOut
from app.services import skills as skills_service

router = APIRouter(prefix="/skills", tags=["skills"])


@router.get("", responses=error_responses(503))
async def list_skills(session: SessionDep) -> list[SkillOut]:
    """Closed skill catalog, ordered by category and name (RF-B-02)."""
    skills = await skills_service.list_catalog(session)
    return [SkillOut.model_validate(skill) for skill in skills]
