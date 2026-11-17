"""Import every model here so Base.metadata is complete for Alembic."""

from app.models.application import Application
from app.models.job_opening import JobOpening, JobOpeningRequirement
from app.models.recruiter import Recruiter
from app.models.recruiter_session import RecruiterSession
from app.models.skill import Skill
from app.models.skill_evidence import SkillEvidence

__all__ = [
    "Application",
    "JobOpening",
    "JobOpeningRequirement",
    "Recruiter",
    "RecruiterSession",
    "Skill",
    "SkillEvidence",
]
