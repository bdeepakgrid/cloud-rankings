"""
Agent 3 – Aggregator
Inserts all JobQualifications into SQLite, then generates a ranked report
of AWS / Azure / GCP certification mentions with 2026-era cert highlights.
"""

from __future__ import annotations
import json
import logging
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from models.schemas import AuditState, JobQualifications, CloudCertification
from config import DB_PATH

logger = logging.getLogger(__name__)


# ── DDL ───────────────────────────────────────────────────────────────────────

DDL = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id                     TEXT PRIMARY KEY,
    company                    TEXT,
    job_title                  TEXT,
    platform                   TEXT,
    posted_date                TEXT,
    location                   TEXT,
    years_experience_required  INTEGER,
    raw_url                    TEXT,
    scraped_at                 TEXT
);

CREATE TABLE IF NOT EXISTS qualifications (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id   TEXT REFERENCES jobs(job_id),
    qual     TEXT
);

CREATE TABLE IF NOT EXISTS certifications (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id           TEXT REFERENCES jobs(job_id),
    provider         TEXT,
    cert_name        TEXT,
    is_2026_era      INTEGER,
    requirement_level TEXT
);

CREATE TABLE IF NOT EXISTS cloud_mentions (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id   TEXT REFERENCES jobs(job_id),
    provider TEXT,
    mention  TEXT
);

CREATE TABLE IF NOT EXISTS frameworks (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id   TEXT REFERENCES jobs(job_id),
    framework TEXT
);
"""


# ── Aggregator Agent ──────────────────────────────────────────────────────────

class AggregatorAgent:
    """Persists data to SQLite and produces a ranked audit report."""

    def __init__(self):
        self.db_path = Path(DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.executescript(DDL)
        conn.commit()
        return conn

    async def run(self, state: AuditState) -> AuditState:
        listings: List[JobQualifications] = state.get("job_listings", [])
        logger.info("🗄️   Aggregator: inserting %d records into %s", len(listings), self.db_path)

        conn = self._connect()
        try:
            self._insert_all(conn, listings)
            report = self._generate_report(conn, state)
        finally:
            conn.close()

        # Pretty-print summary
        self._print_summary(report)

        return {
            **state,
            "audit_report": report,
        }

    # ── Insertion ─────────────────────────────────────────────────────────────

    def _insert_all(self, conn: sqlite3.Connection, listings: List[JobQualifications]):
        now = datetime.utcnow().isoformat()
        for job in listings:
            # Upsert job row
            conn.execute(
                """INSERT OR REPLACE INTO jobs
                   (job_id, company, job_title, platform, posted_date,
                    location, years_experience_required, raw_url, scraped_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    job.job_id, job.company, job.job_title, job.platform,
                    job.posted_date, job.location, job.years_experience_required,
                    job.raw_url, now,
                ),
            )
            # Qualifications
            for q in job.required_qualifications:
                conn.execute(
                    "INSERT INTO qualifications (job_id, qual) VALUES (?,?)",
                    (job.job_id, q),
                )
            # Certifications
            for cert in job.preferred_certifications:
                conn.execute(
                    """INSERT INTO certifications
                       (job_id, provider, cert_name, is_2026_era, requirement_level)
                       VALUES (?,?,?,?,?)""",
                    (job.job_id, cert.provider, cert.cert_name,
                     int(cert.is_2026_era), cert.requirement_level),
                )
            # Cloud mentions
            for m in job.aws_mentions:
                conn.execute(
                    "INSERT INTO cloud_mentions (job_id, provider, mention) VALUES (?,?,?)",
                    (job.job_id, "AWS", m),
                )
            for m in job.azure_mentions:
                conn.execute(
                    "INSERT INTO cloud_mentions (job_id, provider, mention) VALUES (?,?,?)",
                    (job.job_id, "Azure", m),
                )
            for m in job.gcp_mentions:
                conn.execute(
                    "INSERT INTO cloud_mentions (job_id, provider, mention) VALUES (?,?,?)",
                    (job.job_id, "GCP", m),
                )
            # Frameworks
            for fw in job.frameworks:
                conn.execute(
                    "INSERT INTO frameworks (job_id, framework) VALUES (?,?)",
                    (job.job_id, fw),
                )
        conn.commit()
        logger.info("🗄️   DB insert complete.")

    # ── Report generation ─────────────────────────────────────────────────────

    def _generate_report(self, conn: sqlite3.Connection, state: AuditState) -> Dict[str, Any]:
        report: Dict[str, Any] = {}

        # ── 1. Overview ───────────────────────────────────────────────────────
        report["overview"] = {
            "total_companies":       state.get("companies_scraped", 0),
            "total_jobs_extracted":  state.get("jobs_extracted", 0),
            "total_errors":          len(state.get("errors", [])),
            "generated_at":          datetime.utcnow().isoformat(),
        }

        # ── 2. Cloud provider ranking (job-level) ─────────────────────────────
        rows = conn.execute(
            """SELECT provider, COUNT(DISTINCT job_id) AS job_count
               FROM cloud_mentions
               GROUP BY provider
               ORDER BY job_count DESC"""
        ).fetchall()
        report["cloud_provider_ranking"] = [
            {"rank": i + 1, "provider": r["provider"], "jobs_mentioning": r["job_count"]}
            for i, r in enumerate(rows)
        ]

        # ── 3. Certification rankings ─────────────────────────────────────────
        all_certs = conn.execute(
            """SELECT provider, cert_name, is_2026_era,
                      COUNT(*) AS mention_count,
                      SUM(CASE WHEN requirement_level='required' THEN 1 ELSE 0 END) AS required_count,
                      SUM(CASE WHEN requirement_level='preferred' THEN 1 ELSE 0 END) AS preferred_count
               FROM certifications
               GROUP BY provider, cert_name, is_2026_era
               ORDER BY mention_count DESC"""
        ).fetchall()

        report["certification_rankings"] = {
            "all": [dict(r) for r in all_certs],
            "2026_era_only": [dict(r) for r in all_certs if r["is_2026_era"]],
        }

        # ── 4. Per-provider cert breakdown ────────────────────────────────────
        for provider in ("AWS", "Azure", "GCP"):
            key = f"{provider.lower()}_certs"
            provider_rows = conn.execute(
                """SELECT cert_name, is_2026_era, requirement_level,
                          COUNT(*) AS count
                   FROM certifications
                   WHERE provider = ?
                   GROUP BY cert_name, is_2026_era, requirement_level
                   ORDER BY count DESC""",
                (provider,),
            ).fetchall()
            report[key] = [dict(r) for r in provider_rows]

        # ── 5. Top companies by AI/ML job postings ───────────────────────────
        company_rows = conn.execute(
            """SELECT company, COUNT(*) AS job_count
               FROM jobs GROUP BY company ORDER BY job_count DESC LIMIT 20"""
        ).fetchall()
        report["top_companies_by_postings"] = [dict(r) for r in company_rows]

        # ── 6. Top ML frameworks ──────────────────────────────────────────────
        fw_rows = conn.execute(
            """SELECT framework, COUNT(DISTINCT job_id) AS jobs_mentioning
               FROM frameworks
               GROUP BY framework
               ORDER BY jobs_mentioning DESC"""
        ).fetchall()
        report["ml_framework_rankings"] = [dict(r) for r in fw_rows]

        # ── 7. Platform breakdown ─────────────────────────────────────────────
        platform_rows = conn.execute(
            "SELECT platform, COUNT(*) AS count FROM jobs GROUP BY platform"
        ).fetchall()
        report["platform_breakdown"] = [dict(r) for r in platform_rows]

        return report

    @staticmethod
    def _print_summary(report: Dict[str, Any]):
        sep = "═" * 60
        print(f"\n{sep}")
        print("  AI/ML JOB MARKET AUDIT — 6-MONTH REPORT")
        print(sep)

        ov = report.get("overview", {})
        print(f"  Companies : {ov.get('total_companies', 0)}")
        print(f"  Jobs      : {ov.get('total_jobs_extracted', 0)}")
        print(f"  Generated : {ov.get('generated_at', '')}")
        print()

        print("  ☁️  CLOUD PROVIDER RANKING (by job mentions)")
        print("  " + "─" * 40)
        for row in report.get("cloud_provider_ranking", []):
            print(f"  {row['rank']}. {row['provider']:8s} → {row['jobs_mentioning']} jobs")
        print()

        print("  🏆  TOP CERTIFICATIONS (2026-ERA)")
        print("  " + "─" * 40)
        for cert in report.get("certification_rankings", {}).get("2026_era_only", [])[:10]:
            print(
                f"  [{cert['provider']:5s}] {cert['cert_name'][:45]:45s}"
                f"  mentions={cert['mention_count']}"
                f"  required={cert['required_count']}"
            )
        print()

        print("  🔧  TOP ML FRAMEWORKS")
        print("  " + "─" * 40)
        for fw in report.get("ml_framework_rankings", [])[:10]:
            print(f"  {fw['framework']:25s} → {fw['jobs_mentioning']} jobs")
        print(sep + "\n")

        # Save JSON report
        report_path = Path(DB_PATH).parent / "audit_report.json"
        with open(report_path, "w") as f:
            json.dump(report, f, indent=2)
        logger.info("📊  Report saved to %s", report_path)
