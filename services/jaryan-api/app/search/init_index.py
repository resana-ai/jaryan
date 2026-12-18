"""
OpenSearch Index Initialization & Persian Mapping Script

Defines the Persian text analyzer, character filters, tokenizers, and
field mappings for the Jaryan canonical jobs index in OpenSearch.
"""

import logging
from typing import Any

logger = logging.getLogger(__name__)

JOBS_INDEX_NAME = "jaryan-jobs"

PERSIAN_INDEX_SETTINGS = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "char_filter": {
                "persian_char_filter": {
                    "type": "mapping",
                    "mappings": [
                        "ي => ی",
                        "ك => ک",
                        "ۀ => ه",
                        "ة => ه",
                        "۰ => 0",
                        "۱ => 1",
                        "۲ => 2",
                        "۳ => 3",
                        "۴ => 4",
                        "۵ => 5",
                        "۶ => 6",
                        "۷ => 7",
                        "۸ => 8",
                        "۹ => 9",
                        "\u200c => ",  # ZWNJ to space for token splitting
                    ],
                }
            },
            "filter": {"persian_stop": {"type": "stop", "stopwords": "_persian_"}},
            "analyzer": {
                "persian_analyzer": {
                    "type": "custom",
                    "tokenizer": "standard",
                    "char_filter": ["persian_char_filter"],
                    "filter": ["lowercase", "persian_stop"],
                }
            },
        },
    },
    "mappings": {
        "properties": {
            "id": {"type": "keyword"},
            "title": {"type": "text", "analyzer": "persian_analyzer", "fields": {"keyword": {"type": "keyword"}}},
            "title_original": {"type": "text"},
            "company": {"type": "text", "analyzer": "persian_analyzer", "fields": {"keyword": {"type": "keyword"}}},
            "description": {"type": "text", "analyzer": "persian_analyzer"},
            "location": {"type": "text"},
            "location_city": {"type": "keyword"},
            "is_remote": {"type": "boolean"},
            "remote_mode": {"type": "keyword"},
            "employment_type": {"type": "keyword"},
            "seniority_level": {"type": "keyword"},
            "salary_min": {"type": "long"},
            "salary_max": {"type": "long"},
            "salary_currency": {"type": "keyword"},
            "skills": {"type": "keyword"},
            "published_at": {"type": "date"},
            "first_seen_at": {"type": "date"},
            "scam_score": {"type": "float"},
            "quality_tier": {"type": "integer"},
            "source_count": {"type": "integer"},
            "status": {"type": "keyword"},
            "sources": {
                "type": "nested",
                "properties": {
                    "id": {"type": "keyword"},
                    "source_slug": {"type": "keyword"},
                    "source_name": {"type": "text"},
                    "source_url": {"type": "keyword"},
                    "is_canonical": {"type": "boolean"},
                },
            },
        }
    },
}


async def ensure_job_index(client: Any, index_name: str = JOBS_INDEX_NAME) -> None:
    """Create the index with its Persian analyzer if it is not there. Raises when OpenSearch refuses."""
    if not await client.indices_exists(index_name):
        await client.indices_create(index_name, PERSIAN_INDEX_SETTINGS)
        logger.info("created OpenSearch index %s", index_name)
