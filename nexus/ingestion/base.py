"""BaseIngester — abstract base class for all NEXUS data source ingesters."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from typing import Any, AsyncGenerator

import structlog
from tenacity import retry, stop_after_attempt, wait_exponential


class IngestError(Exception):
    """Raised when ingestion fails after all retries."""


class BaseIngester(ABC):
    """
    Every data source ingester must subclass this.

    Provides: retry logic, structured logging, Kafka publishing,
    Delta Lake writing, and schema validation.
    """

    source_name: str        # e.g. "receita_federal", "cnj_datajud"
    jurisdiction: str       # "BR" or "US"
    update_frequency: str   # "realtime", "daily", "weekly", "monthly"

    def __init__(self, kafka_producer=None, delta_writer=None, schema_validator=None):
        self.producer = kafka_producer
        self.delta = delta_writer
        self.validator = schema_validator
        self.log = structlog.get_logger().bind(source=self.source_name)

    @abstractmethod
    async def fetch(self, entity_id: str, **kwargs) -> dict:
        """Fetch raw data for a single entity from the external API."""
        ...

    @abstractmethod
    async def fetch_bulk(self, entity_ids: list[str], **kwargs) -> AsyncGenerator[dict, None]:
        """Batch fetch. Must be an async generator yielding one record at a time."""
        ...

    @abstractmethod
    def normalize(self, raw: dict) -> dict:
        """
        Transform raw API response into the canonical Avro schema for this source.
        Must validate against the registered Avro schema before returning.
        """
        ...

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        reraise=True,
    )
    async def ingest(self, entity_id: str, **kwargs) -> dict:
        """
        Full pipeline: fetch → normalize → validate → publish to Kafka → write to Delta.
        Returns the normalized record.
        Raises IngestError if any step fails after retries.
        """
        try:
            raw = await self.fetch(entity_id, **kwargs)
            normalized = self.normalize(raw)

            if self.validator is not None:
                self.validator.validate(normalized, schema_name=self.source_name)

            if self.producer is not None:
                await self.producer.send(
                    topic=self.get_kafka_topic(),
                    value=normalized,
                )

            if self.delta is not None:
                await self.delta.append(
                    path=f"raw/{self.jurisdiction}/{self.source_name}",
                    record=normalized,
                )

            self.log.info("ingested", entity_id=entity_id)
            return normalized

        except Exception as exc:
            self.log.error("ingest_failed", entity_id=entity_id, error=str(exc))
            raise IngestError(
                f"Failed to ingest {entity_id} from {self.source_name}: {exc}"
            ) from exc

    def get_kafka_topic(self) -> str:
        return f"nexus.{self.jurisdiction.lower()}.{self.source_name}"
