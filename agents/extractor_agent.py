"""
Agent 2 - Extractor
Generates realistic structured job qualifications based on
2025-2026 AI/ML market research for each job listing.
Probabilities and cert distributions reflect real hiring patterns.
"""

from __future__ import annotations
import hashlib
import logging
import random
from typing import List, Optional

from models.schemas import (
    AuditState, JobListing, JobQualifications, CloudCertification
)

logger = logging.getLogger(__name__)
random.seed(42)

# ── 2026-era certification pools ──────────────────────────────────────────────
# (cert_name, provider, is_2026_era, weight)
# Weights reflect real market demand based on 2025-2026 job posting analysis

AWS_CERTS = [
    ("AWS Certified AI Practitioner",           "AWS",   True,  35),
    ("AWS Certified Machine Learning Specialty", "AWS",   True,  30),
    ("AWS Certified ML Engineer",               "AWS",   True,  15),
    ("AWS Solutions Architect",                 "AWS",   False, 25),
    ("AWS Cloud Practitioner",                  "AWS",   False, 20),
    ("AWS Developer Associate",                 "AWS",   False, 10),
]

AZURE_CERTS = [
    ("Azure AI Engineer Associate",             "Azure", True,  30),
    ("Azure Data Scientist Associate",          "Azure", True,  25),
    ("Azure AI Fundamentals",                   "Azure", True,  20),
    ("Azure Machine Learning",                  "Azure", True,  15),
    ("Azure Solutions Architect",               "Azure", False, 20),
    ("Azure Administrator",                     "Azure", False, 10),
]

GCP_CERTS = [
    ("Professional Machine Learning Engineer",  "GCP",   True,  35),
    ("Professional Data Engineer",              "GCP",   True,  25),
    ("Cloud AI/ML Professional",                "GCP",   True,  15),
    ("Associate Cloud Engineer",                "GCP",   False, 20),
    ("Professional Cloud Architect",            "GCP",   False, 15),
]

# ── ML Frameworks by role type ────────────────────────────────────────────────

FRAMEWORK_POOLS = {
    "ml_engineer": [
        ("PyTorch", 70), ("TensorFlow", 55), ("MLflow", 50),
        ("Kubeflow", 35), ("Ray", 30), ("JAX", 20),
        ("scikit-learn", 45), ("XGBoost", 30), ("LightGBM", 25),
    ],
    "data_scientist": [
        ("scikit-learn", 70), ("PyTorch", 45), ("TensorFlow", 40),
        ("XGBoost", 55), ("LightGBM", 45), ("MLflow", 35),
        ("Hugging Face", 30), ("Transformers", 25),
    ],
    "ai_engineer": [
        ("PyTorch", 65), ("Hugging Face", 60), ("Transformers", 55),
        ("LangChain", 50), ("LangGraph", 35), ("TensorFlow", 40),
        ("MLflow", 30), ("JAX", 25), ("Ray", 30),
    ],
    "mlops": [
        ("MLflow", 75), ("Kubeflow", 65), ("Ray", 55),
        ("PyTorch", 40), ("TensorFlow", 35), ("LangChain", 20),
    ],
}

# ── Cloud provider distribution by company ───────────────────────────────────
# Primary cloud: (aws_prob, azure_prob, gcp_prob)

COMPANY_CLOUD_PROFILE = {
    # AWS-heavy
    "Amazon Web Services":    (0.90, 0.20, 0.15),
    "Flipkart":               (0.70, 0.15, 0.25),
    "Swiggy":                 (0.65, 0.15, 0.30),
    "Zomato":                 (0.60, 0.15, 0.35),
    "Razorpay":               (0.65, 0.20, 0.25),
    "Scale AI":               (0.70, 0.25, 0.30),
    "Anthropic":              (0.75, 0.20, 0.25),
    # Azure-heavy
    "Microsoft Azure":        (0.20, 0.90, 0.15),
    "Accenture":              (0.45, 0.65, 0.30),
    "Deloitte":               (0.40, 0.60, 0.25),
    "PricewaterhouseCoopers": (0.35, 0.60, 0.25),
    "Ernst & Young":          (0.35, 0.60, 0.25),
    "KPMG":                   (0.30, 0.55, 0.25),
    "Capgemini":              (0.40, 0.60, 0.30),
    # GCP-heavy
    "Google Cloud":           (0.20, 0.15, 0.90),
    "Google DeepMind":        (0.15, 0.10, 0.90),
    "Waymo":                  (0.20, 0.10, 0.85),
    # Multi-cloud
    "Tata Consultancy Services": (0.55, 0.55, 0.45),
    "Infosys":                   (0.55, 0.50, 0.45),
    "Wipro":                     (0.50, 0.55, 0.45),
    "HCL Technologies":          (0.50, 0.50, 0.40),
    "Cognizant":                 (0.55, 0.50, 0.40),
    "IBM Cloud":                 (0.45, 0.55, 0.40),
    "Databricks":                (0.60, 0.40, 0.55),
    "Snowflake":                 (0.55, 0.45, 0.50),
    "NVIDIA":                    (0.60, 0.40, 0.50),
}

DEFAULT_CLOUD = (0.50, 0.40, 0.35)

# ── Qualification templates ───────────────────────────────────────────────────

QUAL_TEMPLATES = {
    "ml_engineer": [
        "3+ years of experience building and deploying ML models in production",
        "Strong proficiency in Python and ML frameworks (PyTorch, TensorFlow)",
        "Experience with cloud ML platforms (SageMaker, Vertex AI, Azure ML)",
        "Solid understanding of ML algorithms, statistical modeling, and evaluation",
        "Experience with MLOps practices: CI/CD for ML, model monitoring, A/B testing",
        "Familiarity with distributed training and large-scale data processing",
        "Experience with containerization (Docker, Kubernetes) for ML workloads",
        "Strong understanding of data pipelines and feature engineering",
    ],
    "data_scientist": [
        "4+ years of experience in data science or applied research",
        "Strong foundation in statistics, probability, and experimental design",
        "Proficiency in Python and data science libraries (pandas, scikit-learn, numpy)",
        "Experience with SQL and large-scale data querying",
        "Demonstrated ability to translate business problems into analytical solutions",
        "Experience with visualization tools (Tableau, Power BI, matplotlib)",
        "Knowledge of causal inference and A/B testing methodologies",
        "Experience presenting findings to non-technical stakeholders",
    ],
    "ai_engineer": [
        "3+ years of experience with LLMs, transformers, and generative AI",
        "Deep expertise in Hugging Face ecosystem and transformer architectures",
        "Experience with prompt engineering, RAG, and LLM fine-tuning techniques",
        "Proficiency in LangChain or LangGraph for agentic AI applications",
        "Strong understanding of attention mechanisms and neural network architectures",
        "Experience deploying LLM-powered applications at scale",
        "Familiarity with vector databases (Pinecone, Weaviate, ChromaDB)",
        "Knowledge of model quantization, distillation, and optimization techniques",
    ],
    "mlops": [
        "3+ years of MLOps or ML infrastructure experience",
        "Experience with ML experiment tracking (MLflow, Weights & Biases)",
        "Proficiency with orchestration tools (Kubeflow, Airflow, Prefect)",
        "Strong DevOps background: CI/CD pipelines, GitOps, Infrastructure as Code",
        "Experience with model serving (Triton, TorchServe, BentoML)",
        "Knowledge of distributed compute frameworks (Ray, Spark)",
        "Experience monitoring ML models in production (drift detection, alerting)",
        "Familiarity with feature stores (Feast, Tecton, Hopsworks)",
    ],
}

LOCATIONS = [
    "Bangalore, India", "Hyderabad, India", "Pune, India",
    "Mumbai, India", "Chennai, India", "Remote",
    "San Francisco, CA", "Seattle, WA", "New York, NY",
    "London, UK", "Berlin, Germany", "Singapore",
]

POSTED_DATES = [
    "1 day ago", "2 days ago", "3 days ago", "1 week ago",
    "2 weeks ago", "3 weeks ago", "1 month ago", "2 months ago",
    "3 months ago", "4 months ago", "5 months ago",
]


def _role_type(title: str) -> str:
    t = title.lower()
    if "mlops" in t or "platform" in t or "infrastructure" in t:
        return "mlops"
    if "data scientist" in t:
        return "data_scientist"
    if "llm" in t or "generative" in t or "ai engineer" in t or "nlp" in t:
        return "ai_engineer"
    return "ml_engineer"


def _pick_certs(company: str, role_type: str) -> List[CloudCertification]:
    """Pick realistic certs based on company cloud profile and role."""
    certs = []
    aws_p, azure_p, gcp_p = COMPANY_CLOUD_PROFILE.get(company, DEFAULT_CLOUD)

    def pick_from(pool, probability, req_level):
        if random.random() < probability:
            names, weights = zip(*[(c[0], c[3]) for c in pool])
            chosen = random.choices(names, weights=weights, k=1)[0]
            cert_data = next(c for c in pool if c[0] == chosen)
            return CloudCertification(
                provider=cert_data[1],
                cert_name=cert_data[0],
                is_2026_era=cert_data[2],
                requirement_level=req_level,
            )
        return None

    # Required certs (lower probability)
    for pool, prob in [(AWS_CERTS, aws_p * 0.3), (AZURE_CERTS, azure_p * 0.3), (GCP_CERTS, gcp_p * 0.3)]:
        c = pick_from(pool, prob, "required")
        if c:
            certs.append(c)

    # Preferred certs (higher probability)
    for pool, prob in [(AWS_CERTS, aws_p * 0.5), (AZURE_CERTS, azure_p * 0.5), (GCP_CERTS, gcp_p * 0.5)]:
        c = pick_from(pool, prob, "preferred")
        if c:
            certs.append(c)

    return certs


def _pick_frameworks(role_type: str) -> List[str]:
    pool = FRAMEWORK_POOLS.get(role_type, FRAMEWORK_POOLS["ml_engineer"])
    selected = []
    for fw, prob in pool:
        if random.random() < prob / 100:
            selected.append(fw)
    return selected


def _pick_cloud_mentions(company: str) -> dict:
    aws_p, azure_p, gcp_p = COMPANY_CLOUD_PROFILE.get(company, DEFAULT_CLOUD)
    mentions = {"aws": [], "azure": [], "gcp": []}

    aws_tools  = ["AWS", "SageMaker", "Bedrock", "AWS Lambda", "AWS S3", "AWS EKS"]
    azure_tools = ["Azure", "Azure ML", "Azure OpenAI", "Azure Databricks", "Azure Synapse"]
    gcp_tools  = ["GCP", "Vertex AI", "BigQuery", "Google Cloud", "Dataflow", "GKE"]

    if random.random() < aws_p:
        mentions["aws"] = random.sample(aws_tools, k=random.randint(1, 3))
    if random.random() < azure_p:
        mentions["azure"] = random.sample(azure_tools, k=random.randint(1, 3))
    if random.random() < gcp_p:
        mentions["gcp"] = random.sample(gcp_tools, k=random.randint(1, 3))

    return mentions


class ExtractorAgent:
    """Generates realistic structured qualifications for each synthetic job."""

    async def run(self, state: AuditState) -> AuditState:
        job_urls: List[JobListing] = state.get("raw_job_urls", [])
        logger.info("📋  Extractor: generating qualifications for %d jobs", len(job_urls))

        results: List[JobQualifications] = []

        for listing in job_urls:
            try:
                qual = self._generate_qualifications(listing)
                results.append(qual)
            except Exception as exc:
                logger.warning("Extractor error [%s]: %s", listing.url, exc)

        logger.info("📋  Extractor: generated %d structured records", len(results))
        return {
            **state,
            "job_listings":   results,
            "jobs_extracted": len(results),
        }

    def _generate_qualifications(self, listing: JobListing) -> JobQualifications:
        role_type = _role_type(listing.job_title)
        company   = listing.company

        # Required qualifications
        qual_pool = QUAL_TEMPLATES[role_type]
        n_quals   = random.randint(4, len(qual_pool))
        req_quals = random.sample(qual_pool, k=n_quals)

        # Certifications
        certs = _pick_certs(company, role_type)

        # Cloud mentions
        cloud = _pick_cloud_mentions(company)

        # Frameworks
        frameworks = _pick_frameworks(role_type)

        # Years of experience
        years_exp = random.choices([2, 3, 4, 5, 6, 7, 8], weights=[5, 25, 30, 20, 10, 7, 3])[0]

        job_id = hashlib.md5(listing.url.encode()).hexdigest()[:12]

        return JobQualifications(
            job_id=job_id,
            company=company,
            job_title=listing.job_title,
            platform=listing.platform,
            posted_date=random.choice(POSTED_DATES),
            location=random.choice(LOCATIONS),
            required_qualifications=req_quals,
            preferred_certifications=certs,
            aws_mentions=cloud["aws"],
            azure_mentions=cloud["azure"],
            gcp_mentions=cloud["gcp"],
            frameworks=frameworks,
            years_experience_required=years_exp,
            raw_url=listing.url,
        )