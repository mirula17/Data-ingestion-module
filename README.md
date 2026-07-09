# Customer Service & Escalation Intelligence Platform: Data Ingestion Module

The **Data Ingestion Module** is a modular, production-ready backend service that fetches customer support tickets from the Atlassian Jira Service Management REST API (v2), validates and cleans the records, transforms them into a normalized relational structure, and stores them in a PostgreSQL database.

This service implements a thread-safe execution lock to prevent overlapping sync runs, supports robust incremental sync logic to resume from the last modified timestamp, and runs a background scheduler via `APScheduler` alongside FastAPI REST endpoints for manual triggers and health monitoring.

---

## Technical Stack

* **Language**: Python 3.12
* **Web Framework**: FastAPI
* **Database & ORM**: PostgreSQL & SQLAlchemy 2.0
* **Data Validation**: Pydantic v2
* **Background Scheduler**: APScheduler (BackgroundScheduler)
* **Testing Suite**: pytest

---

## Project Structure

```text
data_ingestion/
├── app/
│   ├── api/
│   │   ├── deps.py          # API Dependencies (Jira Client and Ingestion service singletons)
│   │   └── endpoints.py     # FastAPI Route definitions (Trigger, Status, History, Tickets, Health)
│   ├── core/
│   │   ├── jira_client.py   # Connector to Jira REST API (auth, pagination, retries, expand changelog)
│   │   ├── ingestion.py     # Core ETL Orchestrator (two-stage locking, transaction safety, user upserts)
│   │   └── scheduler.py     # Periodic background scheduler (APScheduler config)
│   ├── models/              # SQLAlchemy Database Models
│   │   ├── __init__.py      # Exports and metadata registrations
│   │   ├── attachment.py    # Model for attachments
│   │   ├── comment.py       # Model for comments
│   │   ├── component.py     # Model for ticket components
│   │   ├── history.py       # Model for ticket history/changelogs
│   │   ├── job.py           # Model for tracking ingestion runs
│   │   ├── label.py         # Model for ticket labels
│   │   ├── raw_data.py      # Model for saving original raw JSON payloads
│   │   ├── rejected.py      # Model for logging schema parsing validation failures
│   │   ├── ticket.py        # Model for tickets
│   │   └── user.py          # Model for Jira users
│   ├── schemas/             # Pydantic Schemas
│   │   ├── __init__.py      # Exports
│   │   ├── attachment.py    # Attachment schemas
│   │   ├── comment.py       # Comment schemas
│   │   ├── component.py     # Component schemas
│   │   ├── history.py       # Ticket history schemas
│   │   ├── job.py           # Ingestion job schemas
│   │   ├── label.py         # Label schemas
│   │   ├── raw_data.py      # Ticket raw data schemas
│   │   ├── rejected.py      # Rejected record schemas
│   │   ├── ticket.py        # Ticket schemas and Jira v2 raw JSON validation parser
│   │   └── user.py          # User schemas
│   ├── config.py            # Environment configurations (python-dotenv & Pydantic settings)
│   ├── database.py          # SQLAlchemy Session Local maker and engine config
│   └── main.py              # Application entrypoint & FastAPI lifespan context
├── tests/                   # Pytest testing suite
│   ├── conftest.py          # Database and mock client fixtures
│   ├── test_api.py          # Endpoint route tests
│   ├── test_extended.py     # Extended integration, parsing, relationships, and health tests
│   ├── test_ingestion.py    # ETL engine and concurrency lock tests
│   └── test_jira_client.py  # Jira client and HTTP request tests
├── Dockerfile               # Production Docker image configuration
├── docker-compose.yml       # DB and App multi-container setup
├── requirements.txt         # Package dependencies
├── .env.example             # Environment configuration template
├── .gitignore               # Git configuration rules
└── README.md                # System documentation
```

---

## Configuration Settings

Copy `.env.example` to `.env` and fill in your Jira credentials:

```bash
cp .env.example .env
```

| Env Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `DATABASE_URL` | PostgreSQL connection string. | `postgresql://postgres:postgres@localhost:5432/jira_ingestion` |
| `JIRA_URL` | Base URL of your Jira Cloud instance. | `https://your-domain.atlassian.net` |
| `JIRA_EMAIL` | Email address associated with your Jira Account. | `your-email@example.com` |
| `JIRA_API_TOKEN` | Jira Cloud API Token (generated in Atlassian Console). | `your-jira-api-token` |
| `JIRA_PROJECT_KEYS` | Comma-separated list of Project Keys to sync. | `PROJ,SERV` |
| `SYNC_INTERVAL_MINUTES`| Background scheduler sync interval (in minutes). | `15` |
| `BOOTSTRAP_DAYS` | Lookback window (in days) used if the database is empty. | `30` |
| `LOG_LEVEL` | Logging level. | `INFO` |

---

## Running with Docker Compose

To build and run the complete stack (FastAPI application + PostgreSQL 16 database) automatically:

```bash
docker-compose up --build
```

The database container includes healthchecks ensuring PostgreSQL is fully ready before launching the application. 
The application will run on **http://localhost:8000**.

---

## Running Locally

### 1. Set Up Virtual Environment

```bash
python -m venv .venv
# On macOS/Linux: source .venv/bin/activate
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure Environment

Ensure you have a PostgreSQL server running and update `DATABASE_URL` in `.env` to connect to it.

### 3. Launch App

```bash
uvicorn app.main:app --reload
```

The server is available at **http://127.0.0.1:8000**. Access the Swagger API documentation UI at **http://127.0.0.1:8000/docs**.

---

## API Endpoints

### 1. Ingestion Control & Monitor
* **`POST /api/v1/ingest/trigger`**: Triggers a manual sync. Executes asynchronously in a background thread. Returns a `202 Accepted` status code with the running job ID. If a sync job is already active, returns a `409 Conflict` status code.
* **`GET /api/v1/ingest/status/{job_id}`**: Returns the execution state (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`) and sync counters (processed / failed tickets) for the given job.
* **`GET /api/v1/ingest/history`**: Lists the execution history of all sync jobs.

### 2. Querying Ingested Data
* **`GET /api/v1/tickets`**: Lists ingested tickets. Supports pagination (`skip`, `limit`) and filters:
  * `project`: Filter by project key (e.g., `PROJ`).
  * `status`: Filter by status name (e.g., `In Progress`).
  * `priority`: Filter by priority (e.g., `High`).
  * `search`: Case-insensitive search on ticket `summary` and `description`.
* **`GET /api/v1/tickets/{ticket_id}`**: Retrieves a specific ticket's details, including its comments.

### 3. Service Health Status
* **`GET /api/v1/health`**: Returns application details, API health, database connectivity status (`connected` or `disconnected`), and version information.

---

## Running Unit Tests

The test suite runs using `pytest` and uses an in-memory SQLite database, isolating tests from your local database and mocking all HTTP traffic to Jira.

Execute tests using:

```bash
pytest -v
```
