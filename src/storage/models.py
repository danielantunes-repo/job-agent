from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class Job(BaseModel):
    id: Optional[int] = None
    title: str
    company: str
    location: Optional[str] = None
    remote: Optional[bool] = None
    description: str
    stack_mentioned: list[str] = []
    seniority_hint: Optional[str] = None
    source: str
    url: str
    collected_at: datetime = datetime.now()
    score: Optional[int] = None
    score_breakdown: Optional[dict] = None
    status: str = "collected"
    rejection_reason: Optional[str] = None
    contact_email: Optional[str] = None


class Application(BaseModel):
    id: Optional[int] = None
    job_id: int
    job_url: str
    job_title: str
    company: str
    cover_letter: str
    status: str = "pending"
    rejection_reason: Optional[str] = None
    created_at: datetime = datetime.now()
    sent_at: Optional[datetime] = None
    email_to: Optional[str] = None


class LogEntry(BaseModel):
    id: Optional[int] = None
    level: str
    event: str
    details: Optional[str] = None
    created_at: datetime = datetime.now()
