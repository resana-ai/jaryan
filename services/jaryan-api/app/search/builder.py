"""
OpenSearch Query Builder with Persian Normalization

This module provides query building for OpenSearch with Persian language support.
"""

import logging
import uuid
from dataclasses import dataclass
from enum import Enum
from typing import Any

from jaryan_common.matching import JobFilters
from jaryan_common.models import SCAM_HIDDEN

from app.core.config import settings
from app.search.client import get_opensearch_client
from app.search.init_index import JOBS_INDEX_NAME

logger = logging.getLogger(__name__)


@dataclass
class SearchQuery:
    """Built search query"""

    query: dict[str, Any]
    aggregations: dict[str, Any] | None = None
    sort: list[dict[str, str]] | None = None
    from_: int = 0
    size: int = 20
    highlight: dict[str, Any] | None = None


class PersianNormalizer:
    """Persian text normalization"""

    def normalize(self, text: str) -> str:
        """Normalize Persian text"""
        if not text:
            return text

        # Replace Persian Yeh and Kaf
        text = text.replace("ي", "ی").replace("ك", "ک")

        return text


class JobStatus(str, Enum):
    """Job posting status"""

    ACTIVE = "active"
    CLOSED = "closed"
    HIDDEN = "hidden"


class EmploymentType(str, Enum):
    """Employment types"""

    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    CONTRACT = "contract"
    INTERNSHIP = "internship"
    FREELANCE = "freelance"


class JobSearchBuilder:
    """
    Builds OpenSearch queries for job search with Persian normalization.
    """

    def __init__(self) -> None:
        self.normalizer = PersianNormalizer()

    def build_search(
        self,
        query: str | None = None,
        location: str | None = None,
        company: str | None = None,
        salary_min: int | None = None,
        salary_max: int | None = None,
        employment_type: str | None = None,
        skills: list[str] | None = None,
        is_remote: bool | None = None,
        page: int = 1,
        page_size: int = 20,
        status: str = "active",
    ) -> SearchQuery:
        """
        Build OpenSearch query for job search.

        Args:
            query: Search query text
            location: Job location
            company: Company name
            salary_min: Minimum salary
            salary_max: Maximum salary
            employment_type: Employment type filter
            skills: Required skills
            is_remote: Remote work filter
            page: Page number
            page_size: Results per page
            status: Job status filter

        Returns:
            SearchQuery with built OpenSearch DSL
        """
        must_clauses = []
        should_clauses = []
        filter_clauses = []

        # Search query (multi-match across fields)
        if query:
            normalized_query = self.normalizer.normalize(query)
            must_clauses.append(
                {
                    "multi_match": {
                        "query": normalized_query,
                        "fields": ["title^3", "description^2", "company^1.5", "skills"],
                        "operator": "and",
                        "minimum_should_match": "75%",
                    }
                }
            )

        # Location filter
        if location:
            normalized_location = self.normalizer.normalize(location)
            must_clauses.append({"match": {"location": {"query": normalized_location, "operator": "and"}}})

        # Company filter
        if company:
            must_clauses.append({"match": {"company": company}})

        # Salary range
        if salary_min:
            must_clauses.append({"range": {"salary_min": {"gte": salary_min}}})
        if salary_max:
            must_clauses.append({"range": {"salary_max": {"lte": salary_max}}})

        # Employment type
        if employment_type:
            filter_clauses.append({"term": {"employment_type": employment_type}})

        # Skills (should match at least one)
        if skills:
            for skill in skills:
                should_clauses.append({"term": {"skills": skill}})

        # Remote filter
        if is_remote is not None:
            filter_clauses.append({"term": {"is_remote": is_remote}})

        # Status filter (always active by default)
        filter_clauses.append({"term": {"status": status}})

        # Build bool query
        bool_query: dict[str, Any] = {"bool": {}}

        if must_clauses:
            bool_query["bool"]["must"] = must_clauses
        if should_clauses:
            bool_query["bool"]["should"] = should_clauses
            bool_query["bool"]["minimum_should_match"] = 1
        if filter_clauses:
            bool_query["bool"]["filter"] = filter_clauses

        # Build final search query
        search_query = SearchQuery(
            query=bool_query, from_=(page - 1) * page_size, size=page_size, sort=[{"published_at": "desc"}]
        )

        return search_query


class JobQueryValidator:
    """Validates job search queries"""

    def __init__(self) -> None:
        self.max_page_size = 100
        self.max_result_window = 10000

    def validate_search_params(self, page: int, page_size: int, query: str | None = None) -> tuple[bool, str | None]:
        """
        Validate search parameters.

        Returns:
            Tuple of (is_valid, error_message)
        """
        # Validate page
        if page < 1:
            return False, "Page number must be >= 1"

        # Validate page size
        if page_size < 1:
            return False, "Page size must be >= 1"
        if page_size > self.max_page_size:
            return False, f"Page size must be <= {self.max_page_size}"

        # Validate total result window
        from_ = (page - 1) * page_size
        if from_ + page_size > self.max_result_window:
            return False, "Too many results requested. Try different filters."

        # Validate query length
        if query and len(query) > 500:
            return False, "Query too long. Maximum 500 characters."

        return True, None


class SearchService:
    """Ranks jobs with OpenSearch when ``OPENSEARCH_URL`` is set. ``None`` means: ask PostgreSQL instead."""

    def __init__(self, client: Any = None) -> None:
        self.client = client if client is not None else get_opensearch_client() if settings.OPENSEARCH_URL else None
        self.builder = JobSearchBuilder()

    async def ranked_ids(
        self, query: str | None, filters: JobFilters, *, sort: str, offset: int, size: int
    ) -> tuple[list[uuid.UUID], int] | None:
        # only a text query gains from the index; and it does not know the exclusions and ranges an alert may have
        plain = filters.model_dump(exclude_defaults=True).keys() <= {
            "location_city",
            "is_remote",
            "remote_mode",
            "seniority_level",
            "employment_type",
            "skills",
        }
        if self.client is None or not query or sort != "relevance" or not plain:
            return None
        built = self.builder.build_search(query=query, is_remote=filters.is_remote)
        extra = built.query["bool"]["filter"]
        extra.append({"range": {"scam_score": {"lt": SCAM_HIDDEN}}})
        for field in ("location_city", "remote_mode", "seniority_level", "employment_type", "skills"):
            if wanted := getattr(filters, field):
                extra.append({"terms": {field: wanted}})
        body = {"query": built.query, "from": offset, "size": size, "_source": False, "track_total_hits": True}
        try:
            answer = await self.client.search(index=JOBS_INDEX_NAME, body=body)
        except Exception as exc:  # noqa: BLE001 - whatever is wrong with the index, the database still answers
            logger.warning("OpenSearch did not answer, searching PostgreSQL: %s", exc)
            return None
        hits = answer["hits"]
        return [uuid.UUID(hit["_id"]) for hit in hits["hits"]], int(hits["total"]["value"])
