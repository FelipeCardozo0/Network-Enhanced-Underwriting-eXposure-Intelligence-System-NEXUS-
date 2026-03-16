"""Canonical entity registry — Postgres CRUD operations."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID

_METADATA = sa.MetaData()

entity_registry_table = sa.Table(
    "entity_registry",
    _METADATA,
    sa.Column("nei", PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
    sa.Column("primary_cnpj", sa.String(14)),
    sa.Column("primary_ein", sa.String(10)),
    sa.Column("canonical_name", sa.Text, nullable=False),
    sa.Column("jurisdiction", sa.String(2), nullable=False),
    sa.Column("industry_code", sa.String(10)),
    sa.Column("registration_status", sa.Text),
    sa.Column("source_ids", JSONB, default=list),
    sa.Column("first_seen", sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
    sa.Column("last_updated", sa.TIMESTAMP(timezone=True), server_default=sa.func.now()),
    sa.Column("confidence", sa.Float),
    sa.Column("is_individual", sa.Boolean, default=False),
)


class EntityRegistryClient:
    def __init__(self, engine: sa.Engine):
        self._engine = engine

    def upsert_entity(
        self,
        canonical_name: str,
        jurisdiction: str,
        primary_cnpj: str | None = None,
        primary_ein: str | None = None,
        industry_code: str | None = None,
        registration_status: str | None = None,
        source_ids: list | None = None,
        confidence: float | None = None,
        nei: str | None = None,
    ) -> str:
        now = datetime.now(tz=timezone.utc)
        with self._engine.begin() as conn:
            if nei:
                conn.execute(
                    sa.update(entity_registry_table)
                    .where(entity_registry_table.c.nei == uuid.UUID(nei))
                    .values(
                        canonical_name=canonical_name,
                        jurisdiction=jurisdiction,
                        primary_cnpj=primary_cnpj,
                        primary_ein=primary_ein,
                        industry_code=industry_code,
                        registration_status=registration_status,
                        source_ids=source_ids or [],
                        confidence=confidence,
                        last_updated=now,
                    )
                )
                return nei

            new_nei = uuid.uuid4()
            conn.execute(
                sa.insert(entity_registry_table).values(
                    nei=new_nei,
                    canonical_name=canonical_name,
                    jurisdiction=jurisdiction,
                    primary_cnpj=primary_cnpj,
                    primary_ein=primary_ein,
                    industry_code=industry_code,
                    registration_status=registration_status,
                    source_ids=source_ids or [],
                    confidence=confidence,
                    first_seen=now,
                    last_updated=now,
                )
            )
            return str(new_nei)

    def get_by_cnpj(self, cnpj: str) -> dict | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                sa.select(entity_registry_table).where(
                    entity_registry_table.c.primary_cnpj == cnpj
                )
            ).first()
            return dict(row._mapping) if row else None

    def get_by_nei(self, nei: str) -> dict | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                sa.select(entity_registry_table).where(
                    entity_registry_table.c.nei == uuid.UUID(nei)
                )
            ).first()
            return dict(row._mapping) if row else None

    def get_by_ein(self, ein: str) -> dict | None:
        with self._engine.connect() as conn:
            row = conn.execute(
                sa.select(entity_registry_table).where(
                    entity_registry_table.c.primary_ein == ein
                )
            ).first()
            return dict(row._mapping) if row else None

    def search_by_name(self, name: str, jurisdiction: str | None = None) -> list[dict]:
        with self._engine.connect() as conn:
            query = sa.select(entity_registry_table).where(
                sa.func.to_tsvector(
                    "portuguese", entity_registry_table.c.canonical_name
                ).op("@@")(
                    sa.func.plainto_tsquery("portuguese", name)
                )
            )
            if jurisdiction:
                query = query.where(entity_registry_table.c.jurisdiction == jurisdiction)
            rows = conn.execute(query.limit(20)).fetchall()
            return [dict(r._mapping) for r in rows]
