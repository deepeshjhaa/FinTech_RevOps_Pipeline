# FinTech RevOps & Reconciliation Monitor

An end-to-end **Order-to-Settlement ETL pipeline**, **MySQL reconciliation layer**, and **Power BI executive dashboard** built to monitor payment capture rates, gateway conversion performance, MDR fees, and revenue leakage across **₹36.90M** in gross order value.

![FinTech RevOps & Reconciliation Monitor Dashboard](assets/dashboard.png)

> **Note:** Export your final Power BI report as `assets/dashboard.png` so the preview renders above on GitHub. The interactive `.pbix` file is included under `Powerbi/RevOps_Dashboard.pbix`.

---

## Business Problem

In high-volume digital payment workflows, finance and revenue operations teams face three recurring blind spots:
1. **Unreconciled gross-to-net gaps** caused by failed attempts, uncaptured orders, gateway fees (MDR), and delayed settlements.
2. **Messy multi-source data** combining flat CSV exports (`customers`, `orders`, `settlements`) with nested JSON payment attempt logs (`payments.json`).
3. **Silent pipeline failures** when manual script-by-script runs break or leave partial data inside downstream databases and dashboards.

This project automates extraction, cleaning, MySQL loading, audit logging, and crash alerting into a single command while surfacing actionable reconciliation KPIs in Power BI.

---

## Architecture Overview

```mermaid
flowchart LR
    A[raw_source/<br/>CSV & JSON Exports] --> B[scripts/clean_data.py<br/>Pandas ETL & Standardization]
    B --> C[cleaned_data/<br/>4 Clean CSVs]
    C --> D[scripts/load_to_mysql.py<br/>SQLAlchemy + PyMySQL]
    D --> E[(MySQL Database<br/>fintech_revops)]
    E --> F[sql/*.sql<br/>Schema, Analysis & Views]
    F --> G[Power BI Desktop<br/>RevOps_Dashboard.pbix]
    H[scripts/run_pipeline.py<br/>Single-Command Orchestrator] -. executes .-> B
    H -. executes .-> D
    H -. appends .-> I[logs/pipeline.log]
    H -. on crash/failure .-> J[Gmail SMTP SSL Alert]
```

---

## Key Dashboard Metrics & Insights

| Metric | Value | Detail |
| :--- | :---: | :--- |
| **Gross Order Value** | **₹36.90M** | 4,877 clean orders |
| **Captured Payment** | **₹32.59M** | 88.33% capture rate |
| **Net Bank Payout** | **₹30.84M** | ₹631.63K MDR deducted (~1.94% of captured / ~2.01% of gross settled) |
| **Unsettled Stuck Cash** | **₹1.12M** | 138 orders pending settlement (2.8% of total orders) |
| **Reconciliation Accuracy** | **85.13%** | 4,152 reconciled orders |
| **Failed / Unpaid Orders** | **12.0%** | 587 orders (residual of 4,877 − 4,152 − 138) |

### Analytical Takeaways
* **Gross-to-Net Leakage (16.4% / ₹6.06M):** Driven by **~₹4.3M** in failed/uncaptured attempts, **₹1.12M** in unsettled stuck cash across 138 orders, and **~₹632K** in MDR fees.
* **Retry Recovery Performance:** Automated/customer retries recover **67.4%** of initial payment failures (**1,215 of 1,802 orders**).
  * **PayU:** 63.72% first-attempt success | **68.99%** retry recovery *(leader)*
  * **Razorpay:** 62.94% first-attempt success | **68.86%** retry recovery
  * **Cashfree:** 62.44% first-attempt success | **64.36%** retry recovery
* **Gateway Conversion by Method:** PayU leads NetBanking at **90.2%**; across all three gateways and four payment methods (`NetBanking`, `Debit_Card`, `UPI`, `Credit_Card`), conversion ranges between **85.7% and ~90.2%**.
* **Top Payment Failure Drivers (2,362 failed attempts):**
  * Risk Declined: **604** (25.57%)
  * Insufficient Funds: **600** (25.40%)
  * UPI Timeout: **600** (25.40%)
  * Bank Server Down: **558** (23.62%)
* **Customer Acquisition LTV:** Organic leads at **₹33K**, followed by Instagram Ads (**₹31K**), Referral (**₹31K**), and Google Ads (**₹30K**).
* **Order Volume Trend:** Transaction volume is heavily concentrated between **June and November 2026**, with minimal ramp-up/tail activity in earlier months and December.

---

## Data Cleaning & Pipeline Audit

| Table | Raw Input | Clean / Loaded Rows | Key Transformations |
| :--- | :---: | :---: | :--- |
| **`customers`** | 1,035 | **1,000** | Removed 35 duplicate `customer_id` rows; logged null counts (`Email_Id`: 35, `City`: 103) |
| **`orders`** | 5,000 | **4,877** | Removed 123 duplicate, missing-`customer_id`, orphan, and non-positive amount records; standardized mixed date formats |
| **`payments`** | Nested JSON | **6,652** | Flattened `attempts` array via `pd.json_normalize()`; deduplicated `txn_id`; normalized timestamps, amounts, and uppercase status |
| **`settlements`** | CSV | **4,152** | Deduplicated `settlement_id`; cast `gross_amount`, `mdr_fee`, and `net_settled_amount` to numeric; standardized `settlement_date` |

* **Total Rows Loaded:** **16,681 rows** across 4 MySQL tables
* **Observed Local Runtime:** **~9.3 seconds** (`clean_data.py` ~4.5s + `load_to_mysql.py` ~4.8s)

---

## Orchestration & Safety Features (`run_pipeline.py`)

* **Single-Command Execution:** Runs `clean_data.py` followed by `load_to_mysql.py` in strict sequence. Optional `--generate` flag triggers `generate_messy_data.py` only when fresh synthetic data is needed.
* **Fail-Fast Subprocess Guard:** Executes each step in an isolated subprocess with `check=True` so a cleaning failure stops immediately before MySQL loading starts.
* **Schema-Preserving Load Strategy:** Uses `TRUNCATE TABLE` + `append` inside `load_to_mysql.py` to avoid duplicates on repeat full-snapshot runs while keeping existing column types and constraints intact.
* **Centralized Audit Logging:** Captures timestamped run IDs, stdout, warnings, and tracebacks in `logs/pipeline.log` (UTF-8 encoded, append mode).
* **Automated SMTP Failure Alerts:** Loads Gmail credentials from `.env` and sends encrypted `SMTP_SSL` (port `465`) alerts on step failures or unexpected crashes.

---

## Project Structure

```text
FinTech_RevOps_Pipeline/
├── assets/
│   └── dashboard.png              # Exported Power BI preview (add before pushing)
├── cleaned_data/
│   ├── customers_clean.csv
│   ├── orders_clean.csv
│   ├── payments_clean.csv
│   └── settlements_clean.csv
├── logs/                          # pipeline.log generated locally (gitignored)
├── Powerbi/
│   └── RevOps_Dashboard.pbix      # Interactive Power BI dashboard
├── raw_source/
│   ├── customers.csv
│   ├── orders.csv
│   ├── payments.json
│   └── settlements.csv
├── scripts/
│   ├── clean_data.py              # Cleaning, flattening & standardization
│   ├── generate_messy_data.py     # Synthetic data generator (--generate flag)
│   ├── load_to_mysql.py           # MySQL loader (SQLAlchemy + PyMySQL)
│   └── run_pipeline.py            # Orchestrator, logging & SMTP alerts
├── sql/
│   ├── 01_create_tables.sql       # Database & table definitions
│   ├── 02_revops_analysis.sql     # Reconciliation & gateway KPI queries
│   └── 03_create_views.sql        # Reporting views for Power BI
├── .env                           # Local DB & SMTP secrets (gitignored)
├── .gitignore
├── requirements.txt
└── README.md
```

---

## How to Run Locally

### 1. Prerequisites
* **Python 3.10+**
* **MySQL Server** running locally
* **Power BI Desktop** (to open/refresh `Powerbi/RevOps_Dashboard.pbix`)

### 2. Clone & Install Dependencies
```bash
git clone [https://github.com/](https://github.com/)<deepeshjhaa>/FinTech_RevOps_Pipeline.git
cd FinTech_RevOps_Pipeline
pip install -r requirements.txt
```

### 3. Configure `.env`
Create a `.env` file in the project root (never commit this file):

```env
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=fintech_revops

# Optional: enables Gmail SMTP SSL crash alerts
SMTP_USER=your_email@gmail.com
SMTP_APP_PASSWORD=your_16_char_gmail_app_password
```

### 4. Set Up MySQL Tables
Run the SQL scripts in order inside MySQL Workbench or CLI:
1. `sql/01_create_tables.sql`
2. `sql/03_create_views.sql` *(after loading data, or whenever views reference populated tables)*
3. `sql/02_revops_analysis.sql` *(ad-hoc KPI validation)*

### 5. Execute the Pipeline
```bash
# Run ETL + MySQL load using existing files in raw_source/
python scripts/run_pipeline.py

# Optional: regenerate synthetic messy data first, then run ETL + load
python scripts/run_pipeline.py --generate
```

### 6. Refresh Power BI
Open `Powerbi/RevOps_Dashboard.pbix` and click **Refresh** to pull the latest records from `fintech_revops`.

---

## Tech Stack

* **Languages & Processing:** Python, Pandas, JSON Normalization
* **Database & ORM:** MySQL, SQLAlchemy, PyMySQL, SQL Views
* **Automation & Observability:** `subprocess`, `logging`, `smtplib` (Gmail SMTP SSL), `python-dotenv`
* **Visualization:** Power BI Desktop (interactive slicers for Month, Gateway, Payment Method)

---

## Production Roadmap / Future Enhancements

This repository implements a **full-snapshot local batch pipeline**. Planned upgrades for a cloud-scale production setup include:
* **Date-stamped ingestion & `archive/` retention** to prevent accidental raw-file overwrites.
* **Incremental upserts & transactional `DELETE` rollback** in MySQL (replacing full `TRUNCATE`).
* **Dead-letter quarantine routing** exporting rejected records with `rejection_reason` metadata.
* **Cloud automation & scheduling** via AWS (S3 versioning, Lambda/Glue, Athena) or scheduled orchestrators.
