"""
AI/ML Job Market 6-Month Historical Audit
Multi-Agent System: Scout → Extractor → Aggregator
"""

import asyncio
import logging
from typing import TypedDict, Annotated, List
from langgraph.graph import StateGraph, END
from agents.scout_agent import ScoutAgent
from agents.extractor_agent import ExtractorAgent
from agents.aggregator_agent import AggregatorAgent
from models.schemas import AuditState, JobListing

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def build_graph():
    """Construct the LangGraph multi-agent pipeline."""

    workflow = StateGraph(AuditState)

    scout     = ScoutAgent()
    extractor = ExtractorAgent()
    aggregator = AggregatorAgent()

    # Register nodes
    workflow.add_node("scout",      scout.run)
    workflow.add_node("extractor",  extractor.run)
    workflow.add_node("aggregator", aggregator.run)

    # Linear pipeline: Scout → Extractor → Aggregator → END
    workflow.set_entry_point("scout")
    workflow.add_edge("scout",      "extractor")
    workflow.add_edge("extractor",  "aggregator")
    workflow.add_edge("aggregator", END)

    return workflow.compile()


async def main():
    logger.info("🚀  Starting AI/ML Job Market Audit (6-month window)")

    initial_state: AuditState = {
        "raw_job_urls":      [],
        "job_listings":      [],
        "audit_report":      {},
        "errors":            [],
        "companies_scraped": 0,
        "jobs_extracted":    0,
    }

    graph  = build_graph()
    result = await graph.ainvoke(initial_state)

    logger.info("✅  Audit complete.")
    logger.info("   Companies scraped : %d", result["companies_scraped"])
    logger.info("   Jobs extracted    : %d", result["jobs_extracted"])
    logger.info("   Errors            : %d", len(result["errors"]))
    return result


if __name__ == "__main__":
    asyncio.run(main())
