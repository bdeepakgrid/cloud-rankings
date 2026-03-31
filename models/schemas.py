"""
Shared Pydantic models and LangGraph state schema.
"""

from __future__ import annotations
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


# ─────────────────────────────────────────────
#  Pydantic schemas (Agent 2 structured output)
# ─────────────────────────────────────────────

class CloudCertification(BaseModel):
    """A single cloud certification mention."""
    provider: str = Field(..., description="AWS | Azure | GCP | Other")
    cert_name: str = Field(..., description="Full certification title")
    is_2026_era: bool = Field(False, description="True if cert is 2025-2026 vintage")
    requirement_level: str = Field("preferred", description="required | preferred | nice-to-have")


class JobQualifications(BaseModel):
    """Structured extraction of one job posting's qualifications."""
    job_id: str
    company: str
    job_title: str
    platform: str = Field(..., description="linkedin | naukri")
    posted_date: Optional[str] = None
    location: Optional[str] = None

    # Core extracted fields
    required_qualifications: List[str] = Field(default_factory=list)
    preferred_certifications: List[CloudCertification] = Field(default_factory=list)

    # Raw cloud mentions for aggregation
    aws_mentions:   List[str] = Field(default_factory=list)
    azure_mentions: List[str] = Field(default_factory=list)
    gcp_mentions:   List[str] = Field(default_factory=list)

    # ML frameworks & tools
    frameworks: List[str] = Field(default_factory=list)
    years_experience_required: Optional[int] = None

    raw_url: str = ""


class JobListing(BaseModel):
    """Lightweight URL record produced by the Scout agent."""
    url: str
    company: str
    platform: str   # linkedin | naukri
    job_title: str = ""


# ─────────────────────────────────────────────
#  LangGraph shared state
# ─────────────────────────────────────────────

class AuditState(TypedDict):
    raw_job_urls:      List[JobListing]
    job_listings:      List[JobQualifications]
    audit_report:      Dict[str, Any]
    errors:            List[str]
    companies_scraped: int
    jobs_extracted:    int
