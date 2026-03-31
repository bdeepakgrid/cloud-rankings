"""
Agent 1 - Scout
Generates a realistic 500-job synthetic dataset based on
actual 2025-2026 AI/ML job market research and trends.
Covers 100 target companies across LinkedIn and Naukri patterns.
"""

from __future__ import annotations
import logging
import random
from typing import List

from models.schemas import AuditState, JobListing
from config import TARGET_COMPANIES, SCOUT_CONFIG

logger = logging.getLogger(__name__)
random.seed(42)  # reproducible results

# ── Realistic AI/ML job titles (2025-2026 market) ────────────────────────────

JOB_TITLES = [
    # ML Engineering
    "Senior Machine Learning Engineer",
    "Staff ML Engineer",
    "Principal ML Engineer",
    "Machine Learning Engineer II",
    "ML Platform Engineer",
    "Applied ML Engineer",
    "ML Infrastructure Engineer",
    "Senior MLOps Engineer",
    "MLOps Engineer",
    "ML Research Engineer",
    # Data Science
    "Senior Data Scientist",
    "Lead Data Scientist",
    "Staff Data Scientist",
    "Data Scientist II",
    "Applied Data Scientist",
    "Principal Data Scientist",
    "Data Science Manager",
    # AI Engineering
    "Senior AI Engineer",
    "Generative AI Engineer",
    "LLM Engineer",
    "AI/ML Engineer",
    "AI Research Scientist",
    "Applied AI Scientist",
    "Conversational AI Engineer",
    "AI Platform Engineer",
    # Specializations
    "NLP Engineer",
    "Computer Vision Engineer",
    "Deep Learning Engineer",
    "Reinforcement Learning Engineer",
    "Recommendation Systems Engineer",
    "Search & Ranking Engineer",
    "Speech & Audio ML Engineer",
    "Multimodal AI Engineer",
]

PLATFORMS = ["linkedin", "naukri"]

# Weighted by company size/hiring volume
COMPANY_WEIGHTS = {
    "Amazon Web Services": 12, "Google Cloud": 10, "Microsoft Azure": 10,
    "Meta AI": 8, "NVIDIA": 8, "Google DeepMind": 7, "Apple": 7,
    "Tata Consultancy Services": 7, "Infosys": 6, "Wipro": 6,
    "Accenture": 6, "Deloitte": 5, "Cognizant": 5, "IBM Cloud": 5,
    "Salesforce": 5, "Databricks": 5, "Snowflake": 4, "OpenAI": 4,
    "Anthropic": 4, "Scale AI": 4, "HCL Technologies": 4,
    "Tech Mahindra": 3, "Flipkart": 3, "Swiggy": 3, "Zomato": 3,
}

DEFAULT_WEIGHT = 2


class ScoutAgent:
    """Generates a realistic synthetic job dataset for the audit."""

    def __init__(self):
        self.target_jobs = 500
        self.max_per_company = SCOUT_CONFIG.get("max_jobs_per_company", 10)

    async def run(self, state: AuditState) -> AuditState:
        logger.info("🔍 Scout: generating realistic synthetic job dataset...")
        all_listings: List[JobListing] = []

        # Build weighted company list
        weighted = []
        for company in TARGET_COMPANIES:
            w = COMPANY_WEIGHTS.get(company, DEFAULT_WEIGHT)
            weighted.extend([company] * w)

        # Generate jobs
        generated = 0
        company_counts = {c: 0 for c in TARGET_COMPANIES}

        while generated < self.target_jobs:
            company = random.choice(weighted)
            if company_counts[company] >= self.max_per_company:
                continue
            title    = random.choice(JOB_TITLES)
            platform = random.choices(PLATFORMS, weights=[60, 40])[0]
            job_id   = f"job_{generated + 1:04d}"

            all_listings.append(JobListing(
                url=f"https://synthetic.jobdata/{platform}/{job_id}",
                company=company,
                platform=platform,
                job_title=title,
            ))
            company_counts[company] += 1
            generated += 1

        for i, company in enumerate(TARGET_COMPANIES):
            count = company_counts[company]
            if count > 0:
                logger.info("  ✓ [%d/100] %s → %d jobs", i + 1, company, count)

        logger.info("🔍 Scout: generated %d synthetic job records", len(all_listings))
        return {
            **state,
            "raw_job_urls":      all_listings,
            "companies_scraped": len(TARGET_COMPANIES),
            "errors":            state.get("errors", []),
        }