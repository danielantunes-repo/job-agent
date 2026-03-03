import re

from ..storage.db import update_job
from ..storage.models import Job

SENIOR_PATTERNS = [
    r"\bsênior\b", r"\bsenior\b", r"\b(s[eê]nior|sr\.?)\s+(obrigat[oó]rio|required|only)\b",
    r"\blead\s+developer\b", r"\btech\s+lead\b", r"\blead\s+engineer\b",
    r"\bstaff\s+engineer\b", r"\bprincipal\s+engineer\b",
]

EXPERIENCE_PATTERNS = [
    r"\b([3-9]|\d{2})\+?\s*anos?\s+de\s+experi[eê]ncia\b",
    r"\b([3-9]|\d{2})\+?\s*years?\s+of\s+experience\b",
    r"\bminimum\s+([3-9]|\d{2})\s+years?\b",
    r"\bmínimo\s+([3-9]|\d{2})\s+anos?\b",
]

COMPILED_SENIOR = [re.compile(p, re.IGNORECASE) for p in SENIOR_PATTERNS]
COMPILED_EXPERIENCE = [re.compile(p, re.IGNORECASE) for p in EXPERIENCE_PATTERNS]


def pre_filter(job: Job) -> tuple[bool, str | None]:
    """Returns (passes, rejection_reason). True means the job passes."""
    text = f"{job.title} {job.description}".lower()

    for pattern in COMPILED_SENIOR:
        if pattern.search(text):
            return False, "seniority_mismatch"

    for pattern in COMPILED_EXPERIENCE:
        if pattern.search(text):
            return False, "experience_years_required"

    return True, None


def apply_filters(jobs: list[Job]) -> tuple[list[Job], list[Job]]:
    """Returns (passing_jobs, rejected_jobs)."""
    passing: list[Job] = []
    rejected: list[Job] = []

    for job in jobs:
        passes, reason = pre_filter(job)
        if passes:
            passing.append(job)
        else:
            rejected.append(job)
            if job.id:
                update_job(job.id, status="rejected", rejection_reason=reason)
            job.status = "rejected"
            job.rejection_reason = reason

    return passing, rejected
