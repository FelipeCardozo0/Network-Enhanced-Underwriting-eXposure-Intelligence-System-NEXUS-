-- NEXUS Canonical Entity Registry Schema
-- Run automatically by Postgres on first boot

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ── Canonical entity registry ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS entity_registry (
    nei                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    primary_cnpj        VARCHAR(14),
    primary_ein         VARCHAR(10),
    canonical_name      TEXT NOT NULL,
    jurisdiction        CHAR(2) NOT NULL,
    industry_code       VARCHAR(10),
    registration_status TEXT,
    source_ids          JSONB DEFAULT '[]',
    first_seen          TIMESTAMPTZ DEFAULT NOW(),
    last_updated        TIMESTAMPTZ DEFAULT NOW(),
    confidence          FLOAT,
    is_individual       BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_entity_registry_cnpj ON entity_registry (primary_cnpj);
CREATE INDEX IF NOT EXISTS idx_entity_registry_ein  ON entity_registry (primary_ein);
CREATE INDEX IF NOT EXISTS idx_entity_registry_name ON entity_registry USING gin(to_tsvector('portuguese', canonical_name));

-- ── FIDC registry ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS fidc_registry (
    cnpj_fundo          VARCHAR(14) PRIMARY KEY,
    nome_fundo          TEXT NOT NULL,
    administrador_cnpj  VARCHAR(14),
    custodiante_cnpj    VARCHAR(14),
    gestor_cnpj         VARCHAR(14),
    data_constituicao   DATE,
    tipo                VARCHAR(20),
    classe              VARCHAR(50),
    status              VARCHAR(20) DEFAULT 'ATIVO',
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fidc_registry_administrador ON fidc_registry (administrador_cnpj);
CREATE INDEX IF NOT EXISTS idx_fidc_registry_status ON fidc_registry (status);

-- ── Reclame Aqui slug mapping ───────────────────────────────────────
CREATE TABLE IF NOT EXISTS reclame_aqui_slugs (
    cnpj                VARCHAR(14) PRIMARY KEY,
    slug                TEXT NOT NULL,
    company_name        TEXT,
    resolved_at         TIMESTAMPTZ DEFAULT NOW()
);

-- ── Raw ingestion audit log ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS ingestion_log (
    id                  BIGSERIAL PRIMARY KEY,
    source              TEXT NOT NULL,
    jurisdiction        CHAR(2) NOT NULL,
    entity_id           TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ DEFAULT NOW(),
    status              TEXT NOT NULL,
    error_message       TEXT,
    record_count        INT DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_ingestion_log_source ON ingestion_log (source, entity_id);
CREATE INDEX IF NOT EXISTS idx_ingestion_log_date ON ingestion_log (ingested_at);

-- ── Litigation summary cache ────────────────────────────────────────
CREATE TABLE IF NOT EXISTS litigation_summary (
    cnpj                        VARCHAR(14) NOT NULL,
    computed_at                 TIMESTAMPTZ NOT NULL,
    total_active_cases          INT DEFAULT 0,
    labor_cases_active          INT DEFAULT 0,
    tax_cases_active            INT DEFAULT 0,
    commercial_cases_active     INT DEFAULT 0,
    estimated_total_exposure_brl FLOAT,
    PRIMARY KEY (cnpj, computed_at)
);

CREATE INDEX IF NOT EXISTS idx_litigation_summary_cnpj ON litigation_summary (cnpj);
