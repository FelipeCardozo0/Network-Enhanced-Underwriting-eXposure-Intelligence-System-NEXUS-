// NEXUS Knowledge Graph — Schema Constraints and Indexes

// ── Uniqueness constraints ──────────────────────────────────────────
CREATE CONSTRAINT company_nei_unique IF NOT EXISTS
  FOR (c:COMPANY) REQUIRE c.nei IS UNIQUE;

CREATE CONSTRAINT individual_cpf_hash_unique IF NOT EXISTS
  FOR (i:INDIVIDUAL) REQUIRE i.cpf_hash IS UNIQUE;

CREATE CONSTRAINT litigation_process_unique IF NOT EXISTS
  FOR (l:LITIGATION) REQUIRE l.process_number IS UNIQUE;

CREATE CONSTRAINT fidc_cnpj_unique IF NOT EXISTS
  FOR (f:FIDC_FUND) REQUIRE f.cnpj_fundo IS UNIQUE;

CREATE CONSTRAINT abs_deal_id_unique IF NOT EXISTS
  FOR (a:ABS_DEAL) REQUIRE a.deal_id IS UNIQUE;

CREATE CONSTRAINT collateral_id_unique IF NOT EXISTS
  FOR (col:COLLATERAL) REQUIRE col.id IS UNIQUE;

// ── Performance indexes ─────────────────────────────────────────────
CREATE INDEX company_name_idx IF NOT EXISTS FOR (c:COMPANY) ON (c.name);
CREATE INDEX company_industry_idx IF NOT EXISTS FOR (c:COMPANY) ON (c.industry_code);
CREATE INDEX company_jurisdiction_idx IF NOT EXISTS FOR (c:COMPANY) ON (c.jurisdiction);
CREATE INDEX company_status_idx IF NOT EXISTS FOR (c:COMPANY) ON (c.status);
CREATE INDEX litigation_filing_date_idx IF NOT EXISTS FOR (l:LITIGATION) ON (l.filing_date);
CREATE INDEX litigation_status_idx IF NOT EXISTS FOR (l:LITIGATION) ON (l.status);
CREATE INDEX fidc_status_idx IF NOT EXISTS FOR (f:FIDC_FUND) ON (f.status);
CREATE INDEX individual_jurisdiction_idx IF NOT EXISTS FOR (i:INDIVIDUAL) ON (i.jurisdiction);
