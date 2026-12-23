# Azure Data Pipeline (ETL)

A small Python ETL pipeline that extracts sales/orders data from CSV,
cleans and validates it with pandas, quarantines bad rows with reasons
instead of dropping them silently, and loads the valid rows into a
database — SQLite locally, with an Azure SQL Database load layer ready
to configure.

**Author:** Ganesh Katikala — MSc Cloud Computing student, University of
East London; Microsoft Certified: Azure Data Engineer Associate (2023).

> **Honest status (December 2026):** This project was built and tested
> **locally**. It has **not been deployed to Azure**, and the Azure
> section below is a documented deployment procedure, not a claim that
> any Azure resource exists. The sample data is fictional data created
> for this project. The only results claimed are the local ones shown
> below, which you can reproduce with the commands given.

## What it does

1. **Extract** — reads a CSV, checks the required columns are present,
   and keeps values as strings so type coercion happens in one place.
2. **Transform** — trims whitespace, standardises casing
   (region/category Title Case, status lower case), strips currency
   symbols from prices, coerces `quantity`/`unit_price` to numbers and
   `order_date` to a date, and derives `total_amount = quantity × unit_price`.
3. **Data-quality checks** — nulls, duplicate `order_id`s, invalid
   dates, non-positive or fractional quantities, negative prices, and
   unknown statuses. Failing rows go to a quarantine CSV with a
   `quarantine_reason` column; nothing is discarded silently.
4. **Load** — valid rows into SQLite (standard library only, no setup),
   or into Azure SQL Database via SQLAlchemy/pyodbc when a connection
   string is supplied through an environment variable.

### Verified local run (bundled sample data)

The sample file has 18 fictional orders, including 3 deliberately bad
rows (a duplicate, a negative quantity, and a row with a missing
customer and an unparseable date) to demonstrate quarantine:

```text
$ python -m etl_pipeline --input data/sample_orders.csv
Done: 18 row(s) read, 15 loaded to sqlite:output/orders.db#orders, 3 quarantined -> output/quarantine.csv
Quarantine reasons: {'duplicate_order_id': 1, 'invalid_quantity': 1, 'missing_customer_id': 1, 'invalid_order_date': 1}
```

Test suite: **26 tests, all passing locally** (`python -m pytest -q`),
with no Azure account, credentials, or network access required.

## Architecture

Solid lines are implemented and tested locally. Dashed lines are the
documented Azure design (Blob Storage landing zone → Azure Data Factory
→ Azure SQL Database) that has **not** been deployed yet.

```mermaid
flowchart LR
    subgraph Local["Implemented and tested locally"]
        CSV["CSV file<br/>data/sample_orders.csv"]
        EXTRACT["Extract<br/>etl_pipeline/extract.py"]
        TRANSFORM["Transform / clean<br/>etl_pipeline/transform.py"]
        DQ{"Data-quality<br/>checks"}
        QUAR["Quarantine CSV<br/>output/quarantine.csv"]
        SQLITE[("SQLite<br/>output/orders.db")]
        CSV --> EXTRACT --> TRANSFORM --> DQ
        DQ -->|"valid rows"| SQLITE
        DQ -->|"bad rows + reason"| QUAR
    end

    subgraph Azure["Documented Azure design — not yet deployed"]
        BLOB["Blob Storage<br/>landing-zone container"]
        ADF["Azure Data Factory<br/>pipeline + trigger"]
        AZSQL[("Azure SQL Database<br/>dbo.orders")]
        BLOB -.-> ADF -.-> AZSQL
    end

    CSV -. "upload (procedure below)" .-> BLOB
    DQ -. "alternative: --target azure-sql<br/>(SQLAlchemy / pyodbc)" .-> AZSQL
```

## Data-quality rules

| Check | Rule | Quarantine reason |
| --- | --- | --- |
| Required fields | `order_id`, `customer_id`, `product` must be present | `missing_order_id`, `missing_customer_id`, `missing_product` |
| Duplicates | First `order_id` wins; later copies are quarantined | `duplicate_order_id` |
| Date | `order_date` must parse as a date | `invalid_order_date` |
| Quantity | Must be a positive whole number | `invalid_quantity` |
| Price | Must be a non-negative number (£/$/€ and commas are stripped first) | `invalid_unit_price` |
| Status | One of `completed`, `pending`, `cancelled`, `refunded` | `invalid_status` |

Each run also reports null counts per column, the duplicate IDs found,
and a count per quarantine reason (see the `QualityReport` in
`etl_pipeline/quality.py`).

## Project structure

```text
azure-data-pipeline/
├── .github/workflows/ci.yml   # CI: install, pytest, Docker build + smoke test
├── .dockerignore
├── .env.example               # Azure connection-string template (no real secret)
├── .gitignore
├── Dockerfile                 # python:3.12-slim, non-root user
├── README.md
├── azure/
│   └── create_orders_table.sql  # Azure SQL DDL (documented, not run on Azure)
├── data/
│   └── sample_orders.csv      # 18 fictional orders, 3 deliberately invalid
├── etl_pipeline/
│   ├── __init__.py
│   ├── __main__.py            # python -m etl_pipeline
│   ├── cli.py                 # argparse CLI + logging setup
│   ├── extract.py             # CSV read + required-column validation
│   ├── transform.py           # cleaning + type coercion (pandas)
│   ├── quality.py             # validation, quarantine split, report
│   ├── load.py                # SQLite load; Azure SQL load (env-var config)
│   └── pipeline.py            # orchestration
├── pytest.ini
├── requirements.txt           # pinned runtime deps (pandas, SQLAlchemy)
├── requirements-dev.txt       # runtime + pytest
├── requirements-azure.txt     # optional pyodbc for real Azure SQL loads
└── tests/                     # extract / transform / quality / load / pipeline
```

## Run it locally

Developed and tested on Python 3.12 with the pinned dependencies.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# Run the pipeline on the bundled sample data
python -m etl_pipeline --input data/sample_orders.csv
# -> output/orders.db (15 rows) and output/quarantine.csv (3 rows)

# Run the tests (no Azure or network needed)
python -m pytest -q
```

### CLI options

| Option | Default | Purpose |
| --- | --- | --- |
| `--input` | `data/sample_orders.csv` | Input CSV path |
| `--db` | `output/orders.db` | SQLite file (local target) |
| `--table` | `orders` | Destination table name |
| `--quarantine` | `output/quarantine.csv` | Where quarantined rows are written |
| `--target` | `sqlite` | `sqlite` or `azure-sql` (needs `AZURE_SQL_CONNECTION_STRING`) |
| `--log-level` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` |

### Docker

```bash
docker build -t azure-data-pipeline .
docker run --rm azure-data-pipeline            # runs the sample data into /tmp
docker run --rm azure-data-pipeline --help
```

The image is `python:3.12-slim`, installs only the pinned runtime
dependencies, and runs as a non-root user. It is a batch job (runs once
and exits), so it has no server healthcheck.

### Output schema (`orders` table)

`order_id` (PK), `order_date`, `customer_id`, `customer_name`,
`product`, `category`, `quantity`, `unit_price`, `total_amount`,
`region`, `status`. The SQLite DDL is in `etl_pipeline/load.py`; the
equivalent Azure SQL DDL (with CHECK constraints mirroring the quality
rules) is in `azure/create_orders_table.sql`.

## Azure deployment — documented procedure, not yet deployed

> Nothing below has been run against a real Azure subscription for this
> project. It is the procedure I would follow, written from Azure
> documentation and my Azure Data Engineer Associate studies. Treat
> every `<placeholder>` as a value you must supply, check current Azure
> pricing before creating anything, and delete the resource group when
> finished to avoid ongoing cost.

Design: CSV files land in **Azure Blob Storage** (landing zone),
**Azure Data Factory (ADF)** orchestrates the copy/transform on a
schedule, and curated rows land in **Azure SQL Database**. Bad rows are
written back to a `quarantine` container for inspection. Alternatively,
this repo's Python pipeline can load Azure SQL directly
(`--target azure-sql`), which suits small files and keeps the
data-quality logic in tested code rather than only in ADF mappings.

### 1. Create the resource group and landing-zone storage

```bash
az login
az group create --name rg-data-pipeline --location uksouth

az storage account create \
  --name <globally-unique-storage-account> \
  --resource-group rg-data-pipeline \
  --location uksouth --sku Standard_LRS

az storage container create --name landing    --account-name <storage-account> --auth-mode login
az storage container create --name quarantine --account-name <storage-account> --auth-mode login

# Upload a source file to the landing zone
az storage blob upload \
  --account-name <storage-account> --container-name landing \
  --name orders/sample_orders.csv --file data/sample_orders.csv --auth-mode login
```

### 2. Create Azure SQL Database and the table

```bash
az sql server create \
  --name <globally-unique-sql-server> \
  --resource-group rg-data-pipeline --location uksouth \
  --admin-user <admin-username> --admin-password '<strong-password>'

az sql db create \
  --resource-group rg-data-pipeline --server <sql-server> \
  --name orders-db --service-objective Basic   # check current tiers/pricing first

# Allow your current IP through the server firewall for setup
az sql server firewall-rule create \
  --resource-group rg-data-pipeline --server <sql-server> \
  --name AllowMyIP --start-ip-address <your-ip> --end-ip-address <your-ip>
```

Then run `azure/create_orders_table.sql` against `orders-db` (Azure
portal Query editor, Azure Data Studio, or `sqlcmd`). Prefer Microsoft
Entra authentication and managed identities over SQL passwords where
possible; store any secret in Azure Key Vault, never in this repo.

### 3. Build the Azure Data Factory pipeline

```bash
az datafactory create \
  --resource-group rg-data-pipeline \
  --factory-name <data-factory-name> --location uksouth
```

In ADF Studio (or via ARM/Bicep templates, which would be the next step
for repeatability):

1. **Linked services:** Blob Storage (using the factory's managed
   identity, granted *Storage Blob Data Contributor* on the storage
   account) and Azure SQL Database (managed identity granted a
   least-privilege database role, or credentials referenced from Key
   Vault).
2. **Datasets:** delimited-text dataset over `landing/orders/*.csv`
   (header row, comma delimiter) and an Azure SQL dataset for
   `dbo.orders`.
3. **Pipeline:** a Copy activity (or Mapping Data Flow if cleansing is
   done in ADF) from the CSV dataset to `dbo.orders`, with column
   mapping matching the schema above. For the quarantine pattern, add
   a data-flow branch or a second pipeline that writes rows failing the
   quality rules to the `quarantine` container instead of the table.
   If the Python quality logic is preferred, run this repo's container
   as a step (e.g. Azure Container Instances / Azure Functions) and use
   ADF only for scheduling and monitoring.
4. **Trigger:** a schedule trigger (e.g. daily) or a storage-event
   trigger on new blobs in `landing`.
5. **Monitor:** check pipeline runs in ADF Monitor; alert on failure
   (e.g. Azure Monitor alert on pipeline-run failure).

### 4. Alternative: load Azure SQL directly from this code

```bash
pip install -r requirements-azure.txt   # adds pyodbc
# Also install Microsoft's "ODBC Driver 18 for SQL Server" for your OS.
cp .env.example .env                    # then fill in your own values; never commit .env
export AZURE_SQL_CONNECTION_STRING='mssql+pyodbc:///?odbc_connect=<url-encoded-connection-string>'
python -m etl_pipeline --input data/sample_orders.csv --target azure-sql
```

The connection string is read from the environment only
(`etl_pipeline/load.py`); there is no secret in the codebase, and the
tests verify the Azure path fails cleanly *before* any network activity
when the variable is unset.

### 5. Tear down

```bash
az group delete --name rg-data-pipeline --yes --no-wait
```

## Continuous integration

`.github/workflows/ci.yml` runs on pushes to `main` and on pull
requests: set up Python 3.12, install `requirements-dev.txt`, run
`pytest`, build the Docker image, and smoke-test the container
(`--help` plus a sample-data run). CI needs no Azure credentials
because the tests use SQLite and in-memory data only.

## Screenshots

_To be added after an actual Azure deployment — deliberately left as
placeholders rather than mock-ups:_

- [ ] ADF pipeline canvas (Copy activity / data flow)
- [ ] Successful ADF pipeline run in Monitor
- [ ] `dbo.orders` rows in Azure SQL Query editor
- [ ] Landing-zone and quarantine containers in Blob Storage
- [ ] GitHub Actions CI run (tests + Docker build green)

## Limitations and roadmap

- Batch CSV only; no incremental/streaming ingestion, schema-evolution
  handling, or slowly-changing dimensions yet.
- The SQLite load replaces the table each run; the Azure SQL load
  appends, so re-running the same file against Azure SQL would hit the
  primary-key constraint — an upsert/`MERGE` step is the next improvement.
- Data-quality rules are code, not configuration; a rules file would
  make them reusable across datasets.
- Next steps if deployed: Bicep templates for the Azure resources,
  Key Vault + managed identity throughout, ADF alerts, and the
  screenshots above.

## Skills demonstrated

Python ETL design (extract/transform/load separation), pandas data
cleaning and type coercion, data-quality validation with quarantine and
reporting, SQL schema design, environment-based secret handling,
unit/integration testing with pytest, Docker packaging (slim image,
non-root user), GitHub Actions CI, and Azure data-service design
(Blob Storage landing zone, Azure Data Factory, Azure SQL Database) —
with deployment honestly documented as a procedure, not claimed as done.
