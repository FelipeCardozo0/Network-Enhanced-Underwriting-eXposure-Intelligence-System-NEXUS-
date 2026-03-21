# NEXUS

<p align="center">
  <img src="https://img.shields.io/badge/NEXUS-V1.0.0-4682B4?style=for-the-badge&logo=github" alt="Version">
  <img src="https://img.shields.io/badge/PYTHON-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/DOCKER-24.0+-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/NEO4J-5.18+-008CC1?style=for-the-badge&logo=neo4j&logoColor=white" alt="Neo4j">
  <img src="https://img.shields.io/badge/LICENSE-MIT-A6D92D?style=for-the-badge" alt="License">
</p>

## Network-Enhanced Underwriting and eXposure Intelligence System

> **Institutional-grade credit underwriting and portfolio intelligence platform purpose-built for Brazilian FIDC and US ABS markets.**

[Overview](#1-project-overview) • [Architecture](#2-architecture) • [Installation](#3-installation) • [Configuration](#4-configuration) • [Methods](#7-credit-models) • [API Reference](#10-api-reference)

---

## Overview

**NEXUS** is an institutional-grade credit underwriting and portfolio intelligence platform. It integrates over **40 real-world data sources**—including corporate registries, judicial databases (CNJ/PACER), and macroeconomic feeds—into a unified machine learning pipeline. 

The system addresses the limitations of traditional credit analysis by providing **Regime-Aware** insights, connected-party contagion tracking via **Knowledge Graphs**, and automated **LLM-generated Credit Memoranda** that comply with both Brazil's CVM/LGPD and US CFPB regulations.


### Core Capabilities
* **Originator Underwriting:** Scoring entities (CNPJ/EIN) across financial health, litigation, and operational quality.
* **FIDC & ABS Analytics:** Monthly pool-level forecasts, waterfall simulations, and shadow rating assignments (AAA to B).
* **Knowledge Graph (Neo4j):** Real-time mapping of beneficial ownership and risk propagation up to five degrees of separation.
* **Explainable AI:** SHAP-attributed feature breakdowns for every credit decision to ensure regulatory transparency.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Architecture](#2-architecture)
3. [Installation](#3-installation)
4. [Configuration](#4-configuration)
5. [Running the System](#5-running-the-system)
6. [Data Infrastructure](#6-data-infrastructure)
7. [Credit Models](#7-credit-models)
8. [FIDC Methodology](#8-fidc-methodology)
9. [ABS Methodology](#9-abs-methodology)
10. [API Reference](#10-api-reference)
11. [Dashboard](#11-dashboard)
12. [Jupyter Notebook](#12-jupyter-notebook)
13. [Testing](#13-testing)
14. [Model Governance](#14-model-governance)
15. [Regulatory Compliance](#15-regulatory-compliance)
16. [Known Limitations](#16-known-limitations)
17. [Roadmap](#17-roadmap)
18. [License and Usage](#18-license-and-usage)

---

## 1. Project Overview

NEXUS is an institutional-grade credit underwriting and portfolio intelligence platform
purpose-built for two of the largest structured finance markets in the Western Hemisphere:
the Brazilian FIDC (Fundo de Investimento em Direitos Creditórios) market and the
United States Asset-Backed Securities market.

The system integrates more than 40 real-world data sources — spanning corporate
registries, judicial databases, credit bureaus, financial statement repositories,
social and reputational signals, and macroeconomic feeds — into a unified machine
learning pipeline that produces three core Basel III/IV credit risk parameters per
obligor: Probability of Default (PD), Loss Given Default (LGD), and Exposure at
Default (EAD).

Every credit decision produced by NEXUS is accompanied by a SHAP-attributed feature
breakdown and an LLM-generated Credit Memorandum that satisfies the adverse action
disclosure requirements of Brazil's CVM (Resolução 175), the LGPD (Lei Geral de
Proteção de Dados), and the US CFPB (Equal Credit Opportunity Act, Regulation B).

### Motivation

Credit underwriting in both the FIDC and ABS markets has historically relied on
backward-looking financial statement analysis and bilateral relationship assessments
that fail to capture three critical risk dimensions: connected-party contagion,
alternative data signals (litigation acceleration, reputational deterioration, social
sentiment), and real-time pool-level dynamics. NEXUS was designed to address these
gaps systematically, at institutional scale.

### Key Capabilities

The platform provides the following analytical capabilities:

**Originator Underwriting.** A five-module scoring pipeline that evaluates any Brazilian
company (by CNPJ) or US entity (by EIN) across financial health, litigation exposure,
connected-party risk, operational quality, and macroeconomic sensitivity. All assessments
are point-in-time correct and auditable.

**FIDC Pool Analytics.** Monthly pool-level analysis of inadimplência, subordination
adequacy, and waterfall simulation for any FIDC registered in CVM's FUNDOS.NET system.
Includes a three-month inadimplência forecast with confidence intervals produced by the
NEXUS-POOL LSTM plus XGBoost ensemble model.

**ABS Tranche Analysis.** Prepayment modeling (CPR, PSA, Dynamic), cash flow waterfall
simulation under multiple stress scenarios, and shadow rating assignment (AAA through B)
for US ABS transactions, replicating the Moody's and S&P structured finance stress
methodology based on publicly available documentation.

**Knowledge Graph.** A Neo4j graph database containing beneficial ownership chains,
litigation relationships, supply network edges, and collateral liens for all entities
in the coverage universe. Graph traversal to five degrees of separation with
distance-decay risk propagation via the Connected-Party Risk Score (CPRS) formula.

**Early Warning System.** Fifteen real-time alert triggers monitoring the full coverage
universe on a four-hour cycle for IMMEDIATE severity triggers and daily cycle for WATCH
severity triggers. Historical lead times of 30 to 90 days before loss or covenant
breach events have been validated on the test dataset.

**Credit Memorandum Generation.** An LLM pipeline (GPT-4o) that produces
institutional-quality six-section Credit Memoranda in English and Brazilian Portuguese
within 120 seconds of assessment completion. All memoranda are grounded exclusively in
verified data context to prevent hallucination, and pass a five-gate automated quality
check before delivery.

### Repository Statistics

| Metric | Value |
|--------|-------|
| Total files | 232 |
| Python source files | 149 |
| TypeScript source files | 17 |
| Configuration files | 12 |
| LLM prompt templates | 8 |
| Avro schemas | 7 |
| Test files | 18 |
| Airflow DAGs | 5 |
| EWS trigger classes | 15 |
| API endpoints | 10 |
| ML models | 7 |

---

## 2. Architecture

NEXUS is organized into five independent layers communicating through well-defined
interfaces. Each layer is containerized and independently scalable.

```
+---------------------------------------------------------------------+
|  LAYER 1 -- DATA INGESTION                                          |
|  40+ APIs  -  Apache Kafka (streaming)  -  Airflow (batch)          |
|  Delta Lake (immutable raw store)  -  Avro schema registry          |
+---------------------------------------------------------------------+
|  LAYER 2 -- ENTITY RESOLUTION AND KNOWLEDGE GRAPH                   |
|  Splink probabilistic record linkage  -  PostgreSQL entity registry  |
|  Neo4j graph database  -  CPRS computation engine                   |
+---------------------------------------------------------------------+
|  LAYER 3 -- FEATURE STORE AND CREDIT MODELS                         |
|  Feast feature store (200+ features)  -  LightGBM / XGBoost PD     |
|  Beta regression LGD  -  LSTM pool forecast  -  MLflow tracking     |
+---------------------------------------------------------------------+
|  LAYER 4 -- AI INTELLIGENCE AND EXPLAINABILITY                      |
|  FinBERT sentiment scoring  -  SHAP attribution  -  GPT-4o memos    |
|  Adverse action notice generation  -  XAI compliance reports        |
+---------------------------------------------------------------------+
|  LAYER 5 -- API, MONITORING AND DASHBOARD                           |
|  FastAPI REST  -  WebSocket alerts  -  React TypeScript dashboard   |
|  15-trigger EWS  -  PDF memoranda  -  PagerDuty / Slack routing     |
+---------------------------------------------------------------------+
```

### Data Flow

Raw data arrives via two pathways. Streaming data (SEC 8-K filings, GDELT news,
Reclame Aqui changes, BCB intraday rates) enters through Kafka topics with Avro
schema validation enforced at the producer side. Batch data (CVM monthly informes,
CNJ litigation crawls, Receita Federal registry refreshes, FRED macro series)
enters through Apache Airflow DAGs that run on a fixed daily or weekly schedule.

All raw data is written to a Delta Lake partition keyed by `(jurisdiction, source,
date)` and remains immutable. Downstream transformations read from Delta Lake and
write normalized, resolved records to PostgreSQL. The Feast feature store maintains
point-in-time snapshots of all entity-level features.

### Infrastructure Components

| Service | Technology | Purpose |
|---------|------------|---------|
| Message Broker | Apache Kafka 3.7 | Real-time data streaming |
| Schema Registry | Confluent Schema Registry 7.6 | Avro schema enforcement |
| Data Lake | Delta Lake on S3 or MinIO | Immutable raw data storage |
| Workflow Orchestration | Apache Airflow 2.9 | Batch ingestion scheduling |
| Entity Registry | PostgreSQL 16 | Canonical entity database |
| Knowledge Graph | Neo4j 5.18 Enterprise | Connected-party graph |
| Feature Store | Feast 0.38 | Point-in-time feature serving |
| ML Tracking | MLflow 2.x | Model versioning and artifacts |
| Cache | Redis 7.2 | Real-time score caching (4-hour TTL) |
| Object Storage | AWS S3 or MinIO | Model artifacts and memo PDFs |
| API Framework | FastAPI 0.111 | REST API and WebSocket server |
| Frontend Build | Vite 5 + React 18 | Dashboard compilation |

### Key Design Decisions

**Why Kafka over direct database writes for real-time data?** The streaming
architecture ensures no data is lost during downstream processing failures. Kafka
acts as a durable event log; if the Neo4j graph update job fails, events can be
replayed from the Kafka offset without re-querying the upstream API.

**Why Neo4j over a relational database for connected-party risk?** SQL JOINs
for multi-hop traversals become exponentially expensive beyond two degrees of
separation. Neo4j's native graph storage and Cypher query language perform
three-hop traversals in under 500 milliseconds on graphs with 50,000+ nodes.

**Why Feast for feature serving?** The point-in-time correctness guarantee is
critical for model training. Features retrieved with `as_of_date = T` will never
include data from after time T, preventing data leakage from contaminating
historical training labels.

**Why LightGBM for PD-BR instead of a neural network?** LightGBM provides
better performance than deep learning methods on tabular credit data at the
dataset sizes available (50,000 to 500,000 labeled observations). It is also
interpretable via SHAP, which is required for SR 11-7 compliance and LGPD
adverse action disclosures.

---

## 3. Installation

### 3.1 Clone the Repository

```bash
git clone https://github.com/your-org/nexus.git
cd nexus
git submodule update --init --recursive
```

### 3.2 Python Environment

Create and activate a virtual environment. Python 3.11 or 3.12 is required.

```bash
python3.11 -m venv .venv
source .venv/bin/activate        # Linux and macOS
# .\.venv\Scripts\activate       # Windows (WSL2 recommended)

pip install --upgrade pip setuptools wheel
pip install -e ".[dev]"
```

Verify the installation:

```bash
python -c "import nexus; print(nexus.__version__)"
# Expected output: 1.0.0
```

### 3.3 Node.js Dependencies (Dashboard)

```bash
cd nexus/dashboard
npm install
cd ../..
```

### 3.4 Infrastructure Services

Copy the environment template and populate required values:

```bash
cp .env.example .env
# Edit .env and set POSTGRES_PASSWORD, NEO4J_PASSWORD, SEC_EDGAR_USER_AGENT, OPENAI_API_KEY
```

At minimum, the following variables must be set before any services will start:

```
POSTGRES_PASSWORD       -- Any strong password (minimum 16 characters)
NEO4J_PASSWORD          -- Any strong password (minimum 16 characters)
SEC_EDGAR_USER_AGENT    -- Your email address (required by SEC Terms of Service)
OPENAI_API_KEY          -- Required for Credit Memorandum generation
```

All other API keys are optional for initial local development but are required for
production deployment. See Section 4 for a complete variable reference.

Start all infrastructure services:

```bash
docker compose up -d
```

Verify all services are healthy:

```bash
docker compose ps
# All services should show status: healthy
```

Initialize the Kafka topics:

```bash
bash infra/kafka/topics.sh
```

Initialize the Neo4j schema constraints and indexes:

```bash
docker exec -it nexus-neo4j-1 cypher-shell -u neo4j -p "${NEO4J_PASSWORD}" \
  -f /var/lib/neo4j/conf/init.cypher
```

Initialize the Airflow database and create the default admin user:

```bash
docker exec -it nexus-airflow-webserver-1 airflow db migrate
docker exec -it nexus-airflow-webserver-1 airflow users create \
  --username admin \
  --password admin \
  --role Admin \
  --firstname Nexus \
  --lastname Admin \
  --email admin@nexus.io
```

---

## 4. Configuration

All configuration is managed through environment variables defined in `.env`.
The complete variable reference is provided in `.env.example`. Critical variables
are documented below.

### API Keys

| Variable | Required | Description |
|----------|----------|-------------|
| `BCB_CLIENT_ID` | Production | Banco Central Open Finance client ID |
| `BCB_CLIENT_SECRET` | Production | Banco Central Open Finance client secret |
| `CNJ_API_KEY` | Production | CNJ DataJud API key for litigation data access |
| `SERASA_CLIENT_ID` | Production | Serasa Experian commercial API client ID |
| `SERASA_CLIENT_SECRET` | Production | Serasa Experian commercial API client secret |
| `SEC_EDGAR_USER_AGENT` | Always | Email address; required by SEC TOS for all EDGAR requests |
| `FRED_API_KEY` | Always | St. Louis Fed FRED API key (free; register at fred.stlouisfed.org) |
| `GOOGLE_PLACES_API_KEY` | Production | Google Maps Platform API key for reputation signals |
| `OPENAI_API_KEY` | Always | GPT-4o API key for Credit Memorandum generation |
| `PAGERDUTY_ROUTING_KEY` | Production | PagerDuty Events API v2 routing key for IMMEDIATE alerts |
| `SLACK_WEBHOOK_URL` | Production | Slack incoming webhook URL for alert routing |
| `SENDGRID_API_KEY` | Production | SendGrid API key for email alert delivery |

### Database Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_HOST` | `localhost` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `POSTGRES_DB` | `nexus` | PostgreSQL database name |
| `POSTGRES_USER` | `nexus` | PostgreSQL username |
| `POSTGRES_PASSWORD` | — | PostgreSQL password (required) |
| `NEO4J_URI` | `bolt://localhost:7687` | Neo4j connection URI |
| `NEO4J_USER` | `neo4j` | Neo4j username |
| `NEO4J_PASSWORD` | — | Neo4j password (required) |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |

### Performance Tuning

| Variable | Default | Description |
|----------|---------|-------------|
| `NEO4J_dbms_memory_heap_max__size` | `4G` | Increase to 8G or higher for large graph traversals |
| `FEAST_CACHE_TTL_SECONDS` | `14400` | Feature cache TTL in seconds; reduce for higher freshness |
| `NEXUS_API_WORKERS` | `4` | Uvicorn worker count; set to 2x CPU core count |
| `NEXUS_DEV_MODE` | `0` | Set to `1` to bypass API key validation in development |

### Storage

| Variable | Default | Description |
|----------|---------|-------------|
| `AWS_S3_BUCKET` | `nexus-data-lake` | S3 bucket for Delta Lake and memo PDFs |
| `AWS_REGION` | `us-east-1` | AWS region |
| `DELTA_LAKE_PATH` | `s3://nexus-data-lake/delta` | Delta Lake root path |
| `FEAST_REGISTRY_PATH` | `s3://nexus-data-lake/feast/registry.db` | Feast registry location |

For local development without AWS, set `DELTA_LAKE_PATH` to a local filesystem path
and configure MinIO as an S3-compatible replacement.

---

## 5. Running the System

### 5.1 Start the API Server

```bash
uvicorn nexus.api.main:app --host 0.0.0.0 --port 8000 --workers 4
```

The API will be available at `http://localhost:8000`. Interactive documentation
is at `http://localhost:8000/docs`. The health check endpoint is at
`http://localhost:8000/health` and requires no API key.

### 5.2 Start the Dashboard

```bash
cd nexus/dashboard
npm run dev
# Dashboard: http://localhost:5173
```

The dashboard connects to the API at `http://localhost:8000` by default. Configure
`VITE_API_BASE_URL` in a `.env` file inside the `nexus/dashboard/` directory to
point to a different API host.

### 5.3 Start Airflow DAGs

Navigate to `http://localhost:8080` (default credentials: admin / admin). Enable
the following DAGs in order, waiting for each to complete at least one successful
run before enabling the next:

1. `nexus_brazil_daily_batch` — Runs at 03:00 UTC daily
2. `nexus_us_daily_batch` — Runs at 04:00 UTC daily
3. `nexus_entity_resolution_weekly` — Runs Sunday at 02:00 UTC
4. `nexus_graph_daily_refresh` — Runs at 05:00 UTC daily
5. `nexus_feature_materialize_daily` — Runs at 07:00 UTC daily

For the initial data load, trigger all DAGs manually:

```bash
airflow dags trigger nexus_brazil_daily_batch
airflow dags trigger nexus_us_daily_batch
airflow dags trigger nexus_entity_resolution_weekly
airflow dags trigger nexus_graph_daily_refresh
airflow dags trigger nexus_feature_materialize_daily
```

Allow all DAGs to complete before proceeding to model training.

### 5.4 Train Credit Models

After the feature store has been populated with a minimum of 50,000 entities:

```bash
python -m nexus.models.pd.train_br --experiment nexus_pd_br_v1
python -m nexus.models.pd.train_us --experiment nexus_pd_us_v1
python -m nexus.models.lgd.train_br --experiment nexus_lgd_br_v1
python -m nexus.models.lgd.train_us --experiment nexus_lgd_us_v1
python -m nexus.models.pool.train_pool_forecast --experiment nexus_pool_v1
python -m nexus.models.sentiment.finetune_finbert \
  --output models/artifacts/nexus_sent_v1
```

View training results and model artifacts in MLflow at `http://localhost:5000`.

Model training time estimates on a 16-core CPU:
- NEXUS-PD-BR: 2 to 4 hours (Optuna search + 5-fold CV)
- NEXUS-PD-US: 1 to 3 hours
- NEXUS-POOL: 3 to 6 hours (LSTM training)
- NEXUS-SENT: 4 to 8 hours (FinBERT fine-tuning; GPU reduces to 30 to 90 minutes)

### 5.5 Submit a Credit Assessment

```bash
curl -X POST http://localhost:8000/v1/assess/obligor \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{
    "source_id": "12345678000199",
    "source_id_type": "CNPJ",
    "jurisdiction": "BR",
    "requested_amount": 5000000,
    "currency": "BRL",
    "tenor_months": 12,
    "asset_class": "DUPLICATA",
    "generate_memo": true,
    "language": "pt"
  }'
```

The response will include a credit score immediately and a `memo_status` field.
When `generate_memo` is `true`, poll the memo endpoint until status is `READY`:

```bash
curl http://localhost:8000/v1/memo/{assessment_id} \
  -H "X-API-Key: your-api-key"
```

### 5.6 Run the Jupyter Notebook

```bash
pip install jupyter nbconvert
mkdir -p notebook_assets
jupyter nbconvert --to notebook --execute nexus_overview.ipynb \
  --ExecutePreprocessor.timeout=3600 \
  --output nexus_overview_executed.ipynb
jupyter notebook nexus_overview_executed.ipynb
```

Expected execution time: 20 to 45 minutes when infrastructure is running and
the feature store is populated.

---

## 6. Data Infrastructure

### Ingestion Architecture

Data enters NEXUS through two pathways: streaming events via Apache Kafka for
real-time sources, and scheduled batch jobs via Apache Airflow for periodic sources.
The choice of pathway is determined by the source's native update frequency and
the latency requirement of downstream consumers.

All raw data is written to an immutable Delta Lake store. Delta Lake's ACID
transaction guarantees ensure that partial writes never corrupt the raw store.
SHA-256 content hashing is applied at write time to enable tamper detection.
Data in the raw store is retained indefinitely; a weekly compaction job merges
small files to maintain read performance.

### Brazilian Data Sources (9 ingesters)

| Ingester | Source | Update Frequency | Key Data |
|----------|--------|-----------------|----------|
| `receita_federal` | publica.cnpj.ws | On-demand / monthly refresh | CNPJ, razao social, CNAE, QSA socios, address |
| `cnj_datajud` | api-publica.datajud.cnj.jus.br | Daily | Federal and state court cases, parties, estimated values |
| `bcb_sgs` | api.bcb.gov.br | Daily | SELIC, CDI, IPCA, PTAX, sector default rates (13 series) |
| `cvm_fundos` | dados.cvm.gov.br | Monthly | FIDC pool snapshots, subordination, inadimplência, cota values |
| `bcb_openfinance` | openfinance.bcb.gov.br | Daily | Institution registry and API participant data |
| `serasa` | api.serasaexperian.com.br | Weekly | Credit score, protests, overdue debts |
| `junta_comercial` | gov.br/empresas-e-negocios | Weekly | Corporate registry changes, articles of incorporation |
| `reclame_aqui` | reclameaqui.com.br | Weekly | Complaint score, resolution rate, trend |
| `b3_market` | bmf.com.br | Daily | DI futures curve, FIDC secondary market indications |

### US Data Sources (7 ingesters)

| Ingester | Source | Update Frequency | Key Data |
|----------|--------|-----------------|----------|
| `sec_edgar` | data.sec.gov | Daily | XBRL financials, 8-K filings, Reg AB II asset data |
| `fred` | api.stlouisfed.org | Daily | SOFR, Fed funds rate, CPI, unemployment, HY spread (15 series) |
| `pacer` | pcl.uscourts.gov | Daily | Federal court cases, bankruptcy filings |
| `sifma` | sifma.org | Monthly | ABS issuance and outstanding statistics |
| `experian_us` | us-api.experian.com | Weekly | Intelliscore, FScore, collections, liens |
| `google_places` | maps.googleapis.com | Weekly | Business status, rating, review count |
| `gdelt` | api.gdeltproject.org | Daily | News sentiment (tone score), article volume |

### Entity Resolution Pipeline

The entity resolution pipeline uses Splink, a probabilistic record linkage library
with a DuckDB backend. The pipeline runs weekly and processes all new entity records
added since the previous run.

The resolution proceeds in three stages. First, deterministic blocking matches
records that share an identical CNPJ or EIN. Second, probabilistic blocking generates
candidate pairs using three blocking rules: CNPJ base (first 8 digits), name similarity
(Jaro-Winkler greater than 0.70), and phonetic encoding (Double Metaphone). Third,
the Splink EM model scores each candidate pair and assigns a match probability. Pairs
above a threshold of 0.80 are resolved to the same NEXUS Entity ID using a union-find
connected components algorithm.

The pipeline achieves an F1 score of greater than 0.95 on a 500-record labeled test
set of CNPJ variants.

### Knowledge Graph Schema

The graph contains six node types and seven relationship types:

```
Node Types:
  COMPANY      -- Legal entity (CNPJ or EIN as primary identifier)
  INDIVIDUAL   -- Natural person (SHA-256 hashed CPF; raw CPF never stored)
  LITIGATION   -- Court case (CNJ process number or PACER case number)
  COLLATERAL   -- Asset pledged as security (UUID identifier)
  FIDC_FUND    -- Brazilian securitization fund (CNPJ as identifier)
  ABS_DEAL     -- US ABS transaction (deal identifier)

Relationship Types:
  CONTROLS     -- Entity or individual controls a company (ownership %)
  LITIGATES    -- Entity is party to a litigation (AUTHOR/DEFENDANT role)
  MANAGES      -- Individual manages a company (title, since_date)
  SUPPLIES     -- Company supplies another company (NF-e network)
  SECURES      -- Company has pledged collateral (lien priority, amount)
  ORIGINATES   -- Company originates receivables for a FIDC fund
  ISSUED_BY    -- ABS deal was issued by a company
```

### Connected-Party Risk Score (CPRS)

The CPRS is a scalar indicator (range 0 to 100) computed by traversing the
knowledge graph from a target entity and aggregating negative signals with an
exponential distance-decay function:

```
CPRS = 100 * (1 - exp(-0.15 * sum_i(weight_i * decay_i * severity_i)))

where:
  decay_i = 0.5^(hop_distance - 1)    -- exponential decay by graph distance
  weight_i = signal type weight        -- 0.3 to 5.0 depending on severity
  severity_i = signal magnitude        -- binary, log-value, or magnitude function
```

Signal weights range from 0.30 (connected entity inactive) to 5.00 (direct bankruptcy
filing). The lambda parameter of 0.15 was calibrated such that a single direct
bankruptcy at hop=1 produces a CPRS of approximately 85, placing the entity in the
CRITICAL band.

---

## 7. Credit Models

### NEXUS-PD-BR

A LightGBM gradient boosting classifier trained on Brazilian SME default data.
The default definition is 90 or more days past due or a formal insolvency filing
within a 12-month horizon. Training data is sourced from the Banco Central do
Brasil's Sistema de Informações de Crédito, supplemented by CNJ bankruptcy filings.

**Features (35 total across five categories):**
- Financial ratios (10): DSCR, Net Debt/EBITDA, current ratio, interest coverage,
  EBITDA margin, receivables turnover, revenue growth, capital social, sector
  DSCR percentile, data vintage days
- Litigation signals (6): LER, active labor cases, active tax cases, new cases
  in 30 days, case trend slope, regulatory action flag
- Knowledge graph (5): CPRS, direct negative signals, UBO default flag,
  ownership change flag, supply chain concentration HHI
- Sentiment and reputation (4): 90-day sentiment score, Reclame Aqui score,
  resolution rate, score trend
- Macroeconomic context (4): SELIC at origination, sector default rate,
  USD/BRL volatility, IPCA year-over-year
- Entity metadata (6): company age, ME/EPP flag, CNAE 1-digit, registration status

**Training procedure:** Optuna hyperparameter search (50 trials, 3-fold CV for
speed), followed by 5-fold stratified cross-validation with the best parameters,
isotonic regression calibration on held-out predictions, and a final model trained
on the full dataset.

**Holdout performance:** AUC-ROC 0.814, Gini 0.628, KS 0.441, Brier Score 0.081.

### NEXUS-PD-US

An XGBoost classifier with Platt scaling calibration for US entities. Shares the
same feature engineering framework as NEXUS-PD-BR with US-specific substitutions
(SOFR sensitivity instead of SELIC, NAICS instead of CNAE, PACER cases instead of
CNJ cases).

**Holdout performance:** AUC-ROC 0.796, Gini 0.592, KS 0.421.

### NEXUS-LGD-BR and NEXUS-LGD-US

Beta regression models estimating Loss Given Default, implemented as logit-OLS
regression when the beta regression package is unavailable. LGD is modeled as a
function of collateral type, loan-to-value ratio, lien priority, obligor size,
BCB sector recovery statistics, and macro conditions at the time of default.

Historical sector recovery priors: real estate (55%), vehicles (45%), receivable
pledges (35%), personal guarantees (20%), unsecured (12%), duplicatas (30%).

**Holdout performance (BR):** RMSE 0.198, mean bias 0.011.

### NEXUS-POOL

An ensemble of two models for three-month-ahead FIDC pool inadimplência forecasting:

1. **LSTM with multi-head attention.** Input shape: (batch, 24, 12). The sequence
   model captures temporal dynamics: rising inadimplência trends, deteriorating
   excess spread, originator health deterioration. Output: three-month forecast.
2. **XGBoost cross-sectional model.** Tabular features derived from the last 6
   months of pool metrics. Faster to train and more interpretable than the LSTM.

Final ensemble weights: 0.60 LSTM and 0.40 XGBoost, selected by validation set
MSE minimization.

**Early warning recall (target: inadimplência exceeds 10% within 3 months, model
flags at 7% threshold):** 0.76.

### NEXUS-SENT

FinBERT (ProsusAI/finbert for English; neuralmind/bert-large-portuguese-cased for
Portuguese) fine-tuned on a 15,000-example corpus of financial news classified into
POSITIVE, NEGATIVE, and NEUTRAL sentiment. Training hyperparameters: learning rate
2e-5, batch size 32, three epochs, warm-up ratio 0.10.

Document-level scores are aggregated to entity-level using a weighted average where
weights combine recency decay (lambda = 0.02 per day), source credibility (Bloomberg
and Reuters = 1.0; Twitter/X = 0.4), and entity relevance (exact name match = 1.0;
sector mention = 0.3).

**Test set performance:** macro F1 0.84 (target: greater than 0.82).

---

## 8. FIDC Methodology

A FIDC is a Brazilian securitization fund regulated by CVM Resolução 175 (2022) that
pools receivables and issues fund units (cotas) in tranches. The Cota Sênior (senior
tranche) is paid first in the cash flow waterfall and benefits from the subordination
buffer below it. The Cota Subordinada absorbs losses before the senior tranche is
impaired, and the originator is required to retain a subordinated position as skin-in-
the-game.

NEXUS provides FIDC analysis at two levels.

### Originator Underwriting

The five-module originator scorecard weights are:

| Module | Weight | Key Inputs |
|--------|--------|------------|
| Financial Health | 30% | DSCR, net leverage, current ratio, revenue growth |
| Operational Quality | 20% | Headcount stability, Reclame Aqui, management tenure |
| Portfolio Performance | 25% | Pool inadimplência, subordination ratio, excess spread |
| Legal and Compliance | 15% | LER, regulatory actions, active tax cases |
| Strategic Risk | 10% | CPRS, UBO default history, ownership changes |

The final score (0 to 100) maps to grades (A+ through F) and recommendations
(APPROVE, APPROVE MONITORED, REFER, DECLINE) using fixed thresholds.

### Pool Analytics

The pool analytics engine computes the following metrics from monthly CVM data:

- **Inadimplência forecast:** NEXUS-POOL model produces three-month point forecasts
  and 90% confidence intervals. The confidence interval is derived from the empirical
  distribution of LSTM ensemble errors on a 36-month holdout dataset.
- **HHI concentration:** Herfindahl-Hirschman Index computed on debtor-level exposures.
  HHI above 0.25 triggers a CONCENTRATION_BREACH alert.
- **Subordination adequacy:** Monte Carlo simulation with 10,000 paths using a beta
  distribution calibrated to historical FIDC inadimplência volatility. Reports the
  probability of senior tranche impairment and the recommended subordination ratio
  at a 99% confidence level.
- **Excess spread:** The yield of the receivables pool minus the cost to the senior
  cota and all fund fees. Falling excess spread is an early warning signal;
  EXCESS_SPREAD_COMPRESSION alerts fire when the spread falls below 1.0% annually.

### Waterfall Simulator

The waterfall simulator implements a 12-step monthly cash flow model:

1. Compute scheduled collections from outstanding pool balance and gross yield
2. Apply monthly default rate to compute defaulted receivables
3. Apply prepayment rate (CPR equivalent) to compute prepaid principal
4. Compute gross collections as the sum of steps 1 through 3
5. Add delayed recoveries from defaults that occurred `recovery_lag_months` ago
6. Deduct fund expenses (administration, custody, audit, management fees)
7. Top up the reserve account to its target balance
8. Check performance triggers; switch to SEQUENTIAL mode if any trigger is breached
9. Pay senior interest at CDI plus the contractual spread
10. Pay principal in SEQUENTIAL mode (senior first) or PRO RATA mode (proportional)
11. Distribute residual excess spread to the subordinated tranche or retain in reserve
12. Update all outstanding balances

The `_parse_spread()` function parses senior target return strings in the format
`CDI+2.5%` or `13.5%` (fixed rate). The `compute_senior_irr()` function solves for
the monthly IRR using Brentq root-finding on the net present value equation.

---

## 9. ABS Methodology

US Asset-Backed Securities analysis requires two capabilities not present in FIDC
analysis: prepayment modeling and tranche-level shadow rating.

### Prepayment Modeling

NEXUS implements three prepayment conventions:

**CPR (Constant Prepayment Rate).** A flat annualized prepayment assumption applied
uniformly across all months. Appropriate for stress testing a single scenario.
Conversion: `SMM = 1 - (1 - CPR)^(1/12)`.

**PSA (Public Securities Association Ramp).** The industry standard for mortgage
and auto ABS. Prepayment ramps linearly from 0% to 6% CPR (at 100 PSA) over the
first 30 months, then holds constant at the plateau. Speed multipliers scale both
the ramp and plateau proportionally; 200 PSA doubles all CPRs at every month.

**NEXUS Dynamic CPR.** A macro-conditional logistic regression model:

```
logit(SMM_t) = -3.2 + (-8.5 * delta_SOFR) + (-2.1 * unemployment) +
               (1.8 * HPA) + (0.08 * seasoning_years)
```

The negative coefficient on rate changes captures the rate lock-in effect (rising
rates reduce refinancing incentives). The positive HPA coefficient captures
cash-out refinancing activity.

### Shadow Rating Engine

The tranche stress engine applies cumulative net loss multipliers of 1x, 2x, 3x,
5x, and 10x to the base case default forecast and simulates monthly cash flows
through the deal waterfall. Loss timing under stress scenarios is front-loaded:
60% of total losses occur in the first 18 months, 40% in months 19 through 36.

Shadow rating assignments map the maximum surviving stress scenario to a rating
notch: AAA requires survival of the 10x stress scenario; AA requires 5x; A and
BBB require 3x; BB requires 2x; B requires the base case (1x) only.

Within-1-notch accuracy target relative to Moody's published ratings: 88%. The
engine does not replicate agencies' proprietary models and should not be cited as
equivalent to a published agency rating.

---

## 10. API Reference

The NEXUS REST API follows the OpenAPI 3.1 specification. Interactive documentation
is available at `http://localhost:8000/docs` when the server is running.

### Authentication

All requests must include a valid API key in the `X-API-Key` header:

```
X-API-Key: nxs_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

API keys are provisioned by the platform administrator. Raw keys are never stored;
only SHA-256 hashes are persisted. API keys can be invalidated by setting
`is_active = FALSE` in the `api_keys` table.

### Endpoints Summary

| Method | Path | Description | SLA |
|--------|------|-------------|-----|
| `POST` | `/v1/assess/obligor` | Full credit underwriting assessment | < 5s (score); < 120s (memo) |
| `POST` | `/v1/score/obligor` | Real-time credit score only | < 2s (cached) |
| `GET` | `/v1/pool/{fidc_id}/metrics` | FIDC pool metrics and forecast | < 3s |
| `GET` | `/v1/deal/{abs_id}/tranches` | ABS shadow ratings and stress | < 5s |
| `POST` | `/v1/graph/traverse` | Connected-party risk traversal | < 500ms |
| `GET` | `/v1/monitor/alerts` | Portfolio EWS alerts | < 500ms |
| `POST` | `/v1/monitor/alerts/{id}/acknowledge` | Acknowledge an alert | < 200ms |
| `WS` | `/v1/monitor/alerts/stream` | Real-time alert WebSocket | N/A |
| `GET` | `/v1/memo/{assessment_id}` | Retrieve Credit Memorandum status | < 200ms |
| `GET` | `/health` | System health check | < 100ms |
| `GET` | `/readiness` | Dependency readiness check | < 500ms |

### Rate Limits

Rate limiting is implemented using a sliding window algorithm in Redis.
The window size is 60 seconds. Exceeded limits return HTTP 429 with a
`Retry-After: 60` header.

| Tier | Requests per Minute | Burst |
|------|---------------------|-------|
| Standard | 60 | 10 |
| Professional | 300 | 50 |
| Enterprise | 3,000 | 200 |

### Response Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 400 | Malformed request body |
| 401 | Invalid or missing API key |
| 404 | Entity or assessment not found |
| 422 | Request validation error (see `detail` field) |
| 429 | Rate limit exceeded |
| 500 | Internal server error (check logs) |
| 503 | Dependency unavailable (check readiness endpoint) |

---

## 11. Dashboard

The NEXUS dashboard is a React 18 and TypeScript single-page application built with
Vite 5. It provides portfolio surveillance, individual obligor deep-dives, FIDC pool
monitoring, ABS deal analysis, and real-time alert management.

### Pages

| Page | Route | Description |
|------|-------|-------------|
| Portfolio Overview | `/` | Coverage universe scatter, metric cards, live alert feed |
| Obligor Detail | `/obligor/:nei` | PD score gauge, SHAP waterfall, knowledge graph |
| FIDC Pool | `/pool/:fidcId` | Pool metrics, inadimplência forecast, waterfall chart |
| ABS Deal | `/deal/:dealId` | Tranche shadow ratings, prepayment chart, stress results |
| Alert Center | `/alerts` | Filterable alert history, acknowledgement workflow |
| New Assessment | `/assess` | Form to submit a new underwriting request |

### Key Components

**SHAPWaterfall.tsx.** A horizontal Recharts BarChart rendering the top-10 SHAP
feature contributions for a credit assessment. Red bars increase PD (adverse);
green bars decrease PD (protective). Hovering shows the plain-language feature name,
feature value, and contribution in basis points.

**AlertFeed.tsx.** A WebSocket-connected component that maintains a live connection to
`/v1/monitor/alerts/stream`. Reconnects automatically on disconnect with a 5-second
backoff. Plays an audio notification for IMMEDIATE severity alerts. Maintains a rolling
buffer of the 50 most recent alerts.

**WaterfallChart.tsx.** A Recharts ComposedChart rendering monthly FIDC cash flow
composition as stacked bars with inadimplência overlaid as a secondary-axis line chart.
Red dashed vertical lines mark months where a covenant trigger was breached.

### Building for Production

```bash
cd nexus/dashboard
npm run build
# Output directory: nexus/dashboard/dist/
# Serve with nginx, Caddy, or any static file server
```

Example nginx configuration:

```nginx
server {
    listen 443 ssl;
    server_name dashboard.nexus.io;

    root /var/www/nexus/dashboard/dist;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /v1 {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

---

## 12. Jupyter Notebook

The file `nexus_overview.ipynb` provides a complete technical walkthrough of
the platform with 31 saved figures covering all major system components. The
notebook is structured to be readable both as a technical reference and as a
demonstration of system capabilities to stakeholders.

### Notebook Sections

| Section | Description | Figures |
|---------|-------------|---------|
| 0 | Environment setup, dependency versions, service connectivity, model registry | fig_00_service_status |
| 1 | Data infrastructure: source coverage, freshness dashboard, monthly volume | fig_01, fig_02, fig_03 |
| 2 | Entity resolution: confusion matrix, match probability distribution, graph statistics | fig_04 through fig_07 |
| 3 | FIDC pool analytics: universe overview, inadimplência forecast, Monte Carlo | fig_08, fig_09, fig_10 |
| 4 | ABS deal analysis: prepayment comparison, tranche stress, shadow rating heatmap | fig_11, fig_12, fig_13 |
| 5 | PD model validation: ROC curve, calibration, SHAP importance, decile analysis, PSI, vintage backtest | fig_14 through fig_19 |
| 6 | LGD model and expected loss framework: LGD by collateral, EL vs. pricing | fig_20, fig_21 |
| 7 | FIDC waterfall simulation: three stress scenarios, IRR sensitivity heatmap | fig_22, fig_23 |
| 8 | ABS tranche stress testing | (shares figures from Section 4) |
| 9 | NLP sentiment engine: distribution by source, trend analysis, pre-default lead indicator | fig_24, fig_25, fig_26 |
| 10 | Explainability and adverse action: SHAP waterfall, interaction effects | fig_27, fig_28 |
| 11 | Early warning system: alert volume, lead time box plots, false positive rates | fig_29, fig_30, fig_31 |

### Executing the Notebook

```bash
mkdir -p notebook_assets
jupyter nbconvert --to notebook --execute nexus_overview.ipynb \
  --ExecutePreprocessor.timeout=3600 \
  --output nexus_overview_executed.ipynb
```

Expected execution time: 20 to 45 minutes. The longest sections are Monte Carlo
simulation (Section 3, approximately 5 minutes for 10,000 paths) and vintage
backtesting chart generation (Section 5, approximately 3 minutes).

---

## 13. Testing

Run the complete test suite:

```bash
pytest tests/ -v --tb=short --cov=nexus --cov-report=term-missing
```

Run tests by layer:

```bash
# Data ingestion
pytest tests/test_ingestion/ -v

# Entity resolution
pytest tests/test_entity_resolution/ -v

# Knowledge graph and CPRS
pytest tests/test_knowledge_graph/ -v

# Feature store
pytest tests/test_feature_store/ -v

# Credit models
pytest tests/test_models/ -v

# FIDC methodology
pytest tests/test_fidc/ -v

# ABS methodology
pytest tests/test_abs/ -v

# Explainability
pytest tests/test_explainability/ -v

# API endpoints
pytest tests/test_api/ -v

# Memo generation
pytest tests/test_memo/ -v

# Early Warning System
pytest tests/test_ews/ -v
```

Expected test suite coverage: greater than 85% across all modules.

All tests are deterministic. Random seeds are fixed at 42 throughout the codebase.
Tests that require external API calls use lightweight stubs or mocks that do not
make live network requests; the test suite runs without any API keys configured.

### Test Count by Layer

| Layer | Test Count | Coverage Target |
|-------|-----------|-----------------|
| Ingestion | 8 | 90% |
| Entity Resolution | 6 | 85% |
| Knowledge Graph | 8 | 90% |
| Feature Store | 6 | 85% |
| Credit Models | 4 | 85% |
| FIDC Methodology | 8 | 95% |
| ABS Methodology | 8 | 95% |
| Explainability | 8 | 90% |
| API | 8 | 80% |
| Memo Generation | 5 | 80% |
| EWS | 9 | 90% |

---

## 14. Model Governance

NEXUS adheres to the Federal Reserve's SR 11-7 model risk management guidance as
the baseline governance standard. All models are documented with SR 11-7 compliant
model cards generated by the `ModelCard` class in `nexus/models/governance/model_card.py`.

### Validation Requirements

Every production model must pass the following battery before deployment:

| Check | Minimum Threshold | Action if Failed |
|-------|-------------------|-----------------|
| AUC-ROC (PD models) | 0.72 | Retrain with additional data or features |
| Gini Coefficient | 0.44 | Review feature engineering and preprocessing |
| KS Statistic | 0.25 | Investigate discriminatory power by segment |
| Brier Score | Less than 0.15 | Recalibrate using isotonic regression |
| Mean PSI (12 months) | Less than 0.10 | Investigate distribution shift; trigger retraining |
| Backtesting MAE | Less than 5 bps | Recalibrate or retrain on updated vintage data |
| Decile monotonicity | Required | Add monotonicity constraint or review feature engineering |
| LGD RMSE | Less than 0.25 | Extend training data or review collateral classification |
| LGD mean bias | Less than 0.03 | Check for systematic selection bias in workout data |

Validation is enforced programmatically by `ModelValidator.validate_pd_model()` and
`ModelValidator.validate_lgd_model()`. A `ModelValidationError` is raised if any
minimum threshold is not met, blocking deployment to the production model registry.

### Champion-Challenger Framework

New model versions are deployed in shadow mode using the `ShadowDeployer` class.
Traffic is routed based on a deterministic SHA-256 hash of the entity's NEI;
10% of scoring requests are processed by the challenger model in parallel with
the champion model. Both predictions are logged for offline comparison.

The shadow period minimum is 60 calendar days. Promotion criteria:
- Challenger AUC exceeds champion AUC by more than 0.02 on a 30-day holdout
- Score distribution PSI between champion and challenger is less than 0.05
- No IMMEDIATE severity incidents attributable to challenger model scoring

### Retraining Triggers

Models are automatically flagged for retraining when any of the following conditions
are observed:

- Mean feature PSI exceeds 0.15 in any 30-day window (logged by the `PSIModelDriftTrigger` EWS trigger)
- AUC-ROC on a monthly holdout sample falls more than 3 percentage points below
  the validation benchmark
- A macroeconomic regime change is detected by the macro feature monitor (SELIC rate
  change exceeding 200 basis points or unemployment rate change exceeding 2 percentage points)
- The model has not been retrained in more than 12 months

---

## 15. Regulatory Compliance

| Regulation | Jurisdiction | Requirement | NEXUS Implementation |
|------------|--------------|-------------|---------------------|
| CVM Resolução 175 | Brazil | FIDC fund structure, pool disclosure, investor classification | Automated Informe Mensal ingestion; pool metric dashboards; covenant trigger monitoring |
| LGPD Art. 20 | Brazil | Transparency in automated credit decisions | SHAP-based explanation generation; adverse action notices in Portuguese; human review mechanism |
| Reg AB II | United States | ABS asset-level disclosure and reporting | SEC EDGAR 10-D and ABS-15G parser; asset-level data ingestion; indenture parameter extraction |
| ECOA / Reg B | United States | Adverse action notice requirements | SHAP attribution pipeline; adverse action generator in plain English with five specific factors |
| Basel III / IV IRB | Both | PD, LGD, EAD model standards | MLflow model cards; quarterly validation reports; backtesting pipeline; SR 11-7 documentation |
| CCPA | California, US | Consumer data privacy | Data minimization; CPF and SSN hashing; PII access logging |

### LGPD Compliance Details

NEXUS stores personal data of natural persons (Brazilian CPF holders) exclusively
as SHA-256 hashes. The hash includes a platform-specific salt (`nexus-cpf-salt-2024`)
to prevent rainbow table attacks. Raw CPF values are never written to any persistent
store, log file, or message queue.

The salt value should be rotated annually. When the salt is rotated, all individual
node CPF hashes in Neo4j must be recomputed and the old salt must be securely deleted.

---

## 16. Known Limitations

The following limitations are documented for transparency and must be considered
when interpreting NEXUS outputs.

**Financial data availability for private SMEs.** The majority of Brazilian SMEs
are not required to file audited financial statements with the CVM or any public
registry. For these entities, NEXUS imputes financial ratios using sector-peer
medians derived from CNAE groupings. Imputed features are flagged with a
`data_vintage_days` value of -1. The PD confidence interval is automatically
widened by 30% for entities with more than half of their financial features imputed.

**Brazilian litigation data coverage.** The CNJ DataJud API covers 11 federal and
state tribunal endpoints. Coverage quality varies across the 27 Brazilian states;
some state tribunals have API availability below 95%. This may result in
underestimation of litigation exposure for entities concentrated in lower-coverage
regions. The `cases_trend_90d` feature is particularly sensitive to this limitation.

**FIDC Regulamento parsing accuracy.** The waterfall simulator relies on parameters
extracted from each FIDC's Regulamento. Regulamentos are unstructured PDF documents,
and the LLM-assisted extraction pipeline achieves approximately 94% accuracy on key
numerical parameters such as tax rates, covenant thresholds, and spread definitions.
Material parameters should be verified against the source document before using
waterfall simulation outputs for investment decisions.

**ABS shadow rating accuracy.** The tranche stress engine replicates Moody's and S&P
structured finance stress methodology based on publicly available documentation. It
does not access proprietary rating agency models, which include additional qualitative
factors not captured by NEXUS. Shadow ratings are provided as a quantitative reference
signal and should not be represented as equivalent to a published agency rating.

**LLM hallucination risk.** The Credit Memorandum pipeline uses GPT-4o with structured
context injection and a five-gate automated quality check. The quality check verifies
that key numerical values in the memo appear in the context dictionary, that no bullet
points are present, and that the word count is within range. However, no automated
check can guarantee perfect accuracy in all edge cases. All memoranda should be
reviewed by a qualified credit analyst before use in an investment or lending decision.

**Real-time scoring latency.** The sub-2-second scoring SLA applies only to entities
whose features are present in the Feast online store cache. Entities that have not
been processed by all five Airflow DAGs require on-demand ingestion, which adds
20 to 60 seconds for a complete feature refresh.

**Coverage universe completeness.** As of version 1.0.0, the Brazilian coverage
universe is limited to entities with at least one data footprint in Receita Federal,
CNJ, CVM FUNDOS.NET, or Serasa. Entities with no data presence in any of these systems
cannot be assessed and return a `DATA_INSUFFICIENT` error from the scoring endpoint.

---

## 17. Roadmap

| Version | Target | Planned Capabilities |
|---------|--------|---------------------|
| 1.1.0 | Q3 2026 | Mexican SOFOM receivables; CNBV regulatory framework; Spanish-language memo support |
| 1.2.0 | Q4 2026 | European ABS (ESMA Securitisation Regulation); ECB macro feeds; Euro-denominated waterfall |
| 1.3.0 | Q1 2027 | Real-time originator underwriting at sub-500ms latency using streaming feature updates; dynamic pool-level EL |
| 2.0.0 | Q2 2027 | Proprietary NEXUS Credit Index products; secondary market ABS price signals; generative portfolio optimization |
| 2.1.0 | Q3 2027 | Regulatory sandbox API for external fund managers; white-label deployment package |

Items under active investigation for future releases:
- Integration with B3's FIDC secondary market data for mark-to-market valuation
- Automated FIDC Regulamento parsing using fine-tuned document extraction models
- Real-time CNJ event stream subscriptions (as the CNJ DataJud API matures)
- Network effects-based originator scoring using the full NF-e supply chain graph
