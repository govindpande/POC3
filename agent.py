
from __future__ import annotations
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
import time

class ApplicantProfile(BaseModel):
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    address: str = ""
    linkedin: str = ""
    work_auth: str = ""
    salary_expectation: str = ""

class RunEvent(BaseModel):
    ts: float
    kind: str
    message: str
    data: Dict[str, Any] = Field(default_factory=dict)

class RunState(BaseModel):
    url: str
    profile: ApplicantProfile
    resume_path: Optional[str] = None
    cover_path: Optional[str] = None
    answers: Dict[str, str] = Field(default_factory=dict)
    events: List[RunEvent] = Field(default_factory=list)
    blocked: Optional[str] = None
    done: bool = False

    def log(self, kind: str, message: str, **data: Any) -> None:
        self.events.append(RunEvent(ts=time.time(), kind=kind, message=message, data=data))
