# Part D — Production Data Platform Design

## 1. Architecture Overview

The proposed platform ingests agricultural production statistics and administrative boundaries from multiple countries and data partners on a monthly schedule. It separates immutable source data, validated processing layers, and consumer-ready datasets to support reliable agricultural insurance analytics.

### Architecture diagram

```mermaid
flowchart TD
    A[Government APIs, CSVs, Partner SFTP] --> B[Cloud Object Storage - Raw]
    B --> C[Monthly Orchestrator]
    C --> D[Schema Validation and Ingestion]
    D --> E[Standardisation and Transformation]
    E --> F[Data Quality Gates]
    F -->|Pass| G[Curated Data Warehouse]
    F -->|Fail| H[Quarantine and Failure Reports]
    G --> I[Geospatial Enrichment]
    I --> J[Analytics and Insurance Datasets]
    J --> K[Dashboards, Actuarial Models, APIs]
    C --> L[Monitoring and Alerting]
    F --> L
    G --> M[Consumer Change Notifications]
    M --> K



## 2. Ingestion and Orchestration

A managed workflow orchestrator such as Apache Airflow or a cloud-native equivalent schedules monthly ingestion jobs.

Each country-partner combination is configured independently, allowing different delivery dates, formats, authentication methods, and schemas without duplicating pipeline logic.

The workflow:

1. Checks partner delivery locations and expected reporting periods.
2. Downloads or receives new source files through APIs, SFTP, or secure object-storage uploads.
3. Stores original files in an immutable raw layer with country, partner, reporting period, ingestion timestamp, and file checksum metadata.
4. Validates file availability, schema, encoding, and basic structural requirements.
5. Runs transformations, standardisation, and data quality checks.
6. Publishes validated datasets to curated storage.
7. Updates downstream analytics products and notifies affected consumers.

A monthly schedule is supplemented by event-triggered ingestion when partners deliver files late or submit corrections.

## 3. Storage and Data Organisation

Cloud object storage, such as Amazon S3, Azure Data Lake Storage, or Google Cloud Storage, provides durable and scalable storage.

Suggested layout:

```text
agri-platform/
├── raw/
│   └── country=IN/
│       └── partner=ministry/
│           └── year=2026/month=11/
├── staging/
│   └── country=IN/
│       └── reporting_year=2026/
├── curated/
│   ├── crop_production/
│   ├── district_boundaries/
│   └── district_yield/
├── quarantine/
├── quality_reports/
└── metadata/
Raw files are retained unchanged for auditability and reproducibility. Staging data contains standardised intermediate records. Curated datasets use efficient columnar formats such as Parquet and are partitioned by country and reporting period where appropriate.

A warehouse or analytical database supports structured queries and downstream reporting.

Storage costs are controlled through compression, partitioning, lifecycle policies, and tiered retention. Frequently queried curated data remains in accessible storage, while older raw files can move to lower-cost archival tiers. Excessive small files and unnecessary full-table rewrites are avoided.

## 4. Idempotency, Reruns and Late Corrections

Every ingestion run receives a unique run ID and records its source file checksum, partner, country, reporting period, and processing version.

Idempotency is achieved through deterministic transformations and business-key-based upserts. Reprocessing an unchanged source file must not create duplicate records.

The platform distinguishes between:
- **New deliveries:** previously unseen reporting periods or source versions.
- **Exact re-deliveries:** identical file checksums, which can be safely skipped.
- **Corrections:** changed files for an existing reporting period, which trigger controlled reprocessing.

Corrected source files are stored as new immutable versions rather than overwriting historical raw data. The affected reporting period is rebuilt and validated before the curated dataset is replaced or versioned.

Backfills can be triggered for a selected country, partner, or reporting period. Downstream aggregates and derived insurance metrics are recalculated for affected partitions.

Publication uses a validated staging area and an atomic promotion step so consumers do not see partially processed datasets.

## 5. Data Quality and Failure Handling

Automated checks run before data is promoted to the curated layer.

Checks cover:
- Required fields and completeness.
- Uniqueness of business keys.
- Valid data types, reporting periods, and domain values.
- Non-negative crop area and production.
- Plausibility of production and calculated yields.
- Referential integrity between states, districts, and administrative boundaries.
- Consistency between source records and derived measures.

Each rule has a severity:
- **Blocking:** prevents publication when critical integrity requirements fail.
- **Warning:** allows publication with explicit flags and a recorded exception report.

Failed records are retained in quarantine with rule identifiers, failure reasons, and source lineage. The orchestration workflow records the failure and alerts the responsible data team.

Retries are limited to transient infrastructure or connectivity failures. Data validation failures require investigation, correction, or an explicitly approved exception; they should not be hidden by automatic retries.

## 6. Monitoring, Alerting and Consumer Notifications

Operational monitoring captures:
- Workflow success and failure rates.
- Ingestion latency and partner delivery status.
- Record counts and volume changes.
- Schema changes and unexpected null rates.
- Data quality failures and warning trends.
- Processing duration and storage consumption.
- Freshness of curated datasets.

Alerts are sent through email or team messaging channels when expected deliveries are late, blocking checks fail, processing exceeds service-level expectations, or unusual data changes occur.

Every curated dataset includes a data contract describing its schema, grain, units, keys, and update frequency.

Schema changes are versioned. Backward-compatible additions are communicated through release notes. Breaking changes require a new contract version, advance consumer notification, and a migration period where practical.

Consumers receive notifications when a new validated reporting period is published or when a correction changes previously published figures. Notifications identify the affected country, partner, reporting period, dataset version, and relevant change summary.

## 7. Security and Governance

Access follows least-privilege principles, with separate permissions for ingestion, transformation, administration, and consumption.

Credentials are stored in a managed secrets service rather than source code or configuration files. Data transfers and stored objects are encrypted. Audit logs capture ingestion, processing, publication, and administrative actions.

Dataset metadata records source provenance, processing versions, quality outcomes, and publication timestamps. This supports traceability from insurance analytics back to the original partner submission.

## 8. Key Design Decisions and Trade-offs

- **Immutable raw storage:** preserves source evidence and enables reproducible backfills, at the cost of additional storage.
- **Partitioned processing:** limits reprocessing to affected countries and periods, reducing compute costs.
- **Quality gates:** protect insurance decisions from unreliable data, while warnings preserve potentially useful observations for investigation.
- **Versioned curated datasets:** support corrections and consumer transparency, but require metadata and retention management.
- **Configurable partner ingestion:** accommodates heterogeneous source systems without creating a separate pipeline for every partner.

The design prioritises traceability, data integrity, controlled corrections, and reliable delivery of agricultural datasets used in insurance analysis.
