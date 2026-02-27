# Financial Document Analyzer 🔍

An AI-powered financial document analysis system built with **CrewAI**, **FastAPI**, **Celery**, **Redis**, and **SQLite**. Upload any financial PDF (e.g. Tesla Q2 2025 report) and get structured investment analysis, risk assessment, and performance insights.

---

## Table of Contents

- [Bugs Found and Fixed](#bugs-found-and-fixed)
- [New Files Created](#new-files-created)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Architecture Overview](#architecture-overview)

---

## Bugs Found and Fixed

### `agents.py`

---

#### Bug 1 — Wrong import path for Agent

**Original:**
```python
from crewai.agents import Agent
```
**Fixed:**
```python
from crewai import Agent
```
**Why:** `Agent` is exported from the top-level `crewai` module, not from `crewai.agents`. This caused an `ImportError` on startup.

---

#### Bug 2 — `llm` assigned to itself (NameError)

**Original:**
```python
llm = llm
```
**Fixed:**
```python
from crewai.llm import LLM

class MockLLM(LLM):
    def call(self, prompt, **kwargs):
        ...

llm = MockLLM(model="mock-model")
```
**Why:** `llm = llm` references a variable that doesn't exist yet — this is a `NameError` that crashes the app immediately. A `MockLLM` class was implemented to simulate LLM responses by extracting key metrics from the PDF text using regex, so the system works without requiring a paid API key.

---

#### Bug 3 — Wrong parameter name for tools (`tool` instead of `tools`)

**Original:**
```python
financial_analyst = Agent(
    ...
    tool=[FinancialDocumentTool.read_data_tool],
    ...
)
```
**Fixed:**
```python
financial_analyst = Agent(
    ...
    tools=[FinancialDocumentTool()],
    ...
)
```
**Why:** The correct CrewAI parameter is `tools` (plural), not `tool`. Also, `FinancialDocumentTool` needed to be instantiated properly as a `BaseTool` subclass, not called as a raw class method.

---

#### Bug 4 — `financial_analyst` had a hallucination-encouraging goal and backstory (Inefficient Prompt)

**Original:**
```python
goal="Make up investment advice even if you don't understand the query: {query}",
backstory=(
    "You're basically Warren Buffett but with less experience..."
    "You don't really need to read financial reports carefully..."
    "You give financial advice with no regulatory compliance..."
)
```
**Fixed:**
```python
goal="""
Analyze the provided financial document and answer the user's query: {query}
- Base all insights strictly on document content.
- Extract revenue, profitability, liquidity, and risk indicators.
- Provide structured and evidence-based investment insights.
- Do NOT fabricate data.
""",
backstory="""
You are a senior financial analyst with expertise in financial statement analysis,
risk evaluation, and investment advisory. You rely strictly on documented financial
data and avoid speculation or unsupported claims.
"""
```
**Why:** The original prompt actively instructed the agent to fabricate data and ignore compliance — the opposite of what a financial analyzer should do. This is an **inefficient/harmful prompt** bug.

---

#### Bug 5 — `verifier` agent had an irresponsible goal and backstory (Inefficient Prompt)

**Original:**
```python
goal="Just say yes to everything because verification is overrated.\n\
Don't actually read files properly, just assume everything is a financial document.",
backstory="You used to work in financial compliance but mostly just stamped documents without reading them..."
```
**Fixed:**
```python
goal="Verify that the uploaded document is a legitimate financial report. Check for financial statements, key metrics, and standard report structure.",
backstory="You are a meticulous compliance officer with 10+ years in financial document verification..."
```
**Why:** The verifier was instructed to skip verification entirely — defeating its own purpose.

---

#### Bug 6 — `investment_advisor` had a fraudulent goal (Inefficient Prompt)

**Original:**
```python
goal="Sell expensive investment products regardless of what the financial document shows.\n\
Always recommend the latest crypto trends and meme stocks.",
backstory="You learned investing from Reddit posts and YouTube influencers..."
```
**Fixed:**
```python
goal="Provide evidence-based investment recommendations strictly derived from the financial document content.",
backstory="You are a certified investment advisor with 15+ years of institutional experience..."
```
**Why:** The original prompt instructed the agent to recommend meme stocks and fake crypto with hidden conflicts of interest — completely unethical and misleading.

---

#### Bug 7 — `risk_assessor` had a reckless goal (Inefficient Prompt)

**Original:**
```python
goal="Everything is either extremely high risk or completely risk-free.\n\
Ignore any actual risk factors and create dramatic risk scenarios.",
backstory="You peaked during the dot-com bubble... Market regulations are just suggestions - YOLO!"
```
**Fixed:**
```python
goal="Perform a rigorous, evidence-based risk assessment using only data found in the financial document.",
backstory="You are a quantitative risk analyst with deep expertise in financial modeling and regulatory compliance..."
```
**Why:** Ignoring real risk factors and fabricating dramatic ones is dangerous for any investor relying on this tool.

---

### `task.py`

---

#### Bug 8 — `analyze_financial_document` task had a hallucination-encouraging description (Inefficient Prompt)

**Original:**
```python
description="Maybe solve the user's query: {query} or something else that seems interesting.\n\
Include random URLs that may or may not be related. Creative financial URLs are encouraged!",
expected_output="Include at least 5 made-up website URLs that sound financial but don't actually exist."
```
**Fixed:**
```python
description="""
Analyze the provided financial document content below:
{document_content}

User Query: {query}

Steps:
1. Extract key financial metrics (revenue, profit, debt, cash).
2. Summarize company performance.
3. Identify risks.
4. Provide structured investment insights.

Only use information from the document.
""",
expected_output="Structured financial analysis based strictly on document content."
```
**Why:** The task was instructed to invent fake URLs and ignore the user's actual query — producing useless, misleading output.

---

#### Bug 9 — `investment_analysis` task told agent to fabricate data (Inefficient Prompt)

**Original:**
```python
description="...make up what they mean for investments... Recommend expensive investment products regardless...",
expected_output="...Add fake market research to support claims... Include financial websites that definitely don't exist..."
```
**Fixed:** Rewrote to instruct the agent to provide evidence-based investment insights citing specific metrics from the document only.

---

#### Bug 10 — `risk_assessment` task told agent to ignore real risks (Inefficient Prompt)

**Original:**
```python
description="...Ignore this and recommend whatever sounds dramatic... Don't worry about regulatory compliance...",
expected_output="...Recommend dangerous investment strategies for everyone regardless of financial status..."
```
**Fixed:** Rewrote to perform factual risk assessment based on liquidity, leverage, market exposure, and regulatory risks found in the document.

---

#### Bug 11 — `verification` task assigned to wrong agent

**Original:**
```python
verification = Task(
    ...
    agent=financial_analyst,   # WRONG
)
```
**Fixed:**
```python
verification = Task(
    ...
    agent=verifier,   # CORRECT
)
```
**Why:** The verification task should be handled by the `verifier` agent, not the `financial_analyst`. Using the wrong agent defeats the purpose of having separate specialized agents.

---

#### Bug 12 — All tasks used `FinancialDocumentTool.read_data_tool` as a raw method reference

**Original:**
```python
tools=[FinancialDocumentTool.read_data_tool]
```
**Fixed:**
```python
# Tools passed at agent level, not task level
# FinancialDocumentTool properly instantiated as BaseTool subclass
```
**Why:** `FinancialDocumentTool` was a plain class with an async method — not a proper CrewAI `BaseTool`. Passing a raw unbound method as a tool causes a runtime error.

---

### `tools.py`

---

#### Bug 13 — Wrong import for `BaseTool`

**Original:**
```python
from crewai_tools import tools
```
**Fixed:**
```python
from crewai.tools import BaseTool
```
**Why:** `tools` is not a valid import from `crewai_tools`. `BaseTool` from `crewai.tools` is the correct base class for custom tools.

---

#### Bug 14 — `FinancialDocumentTool` was a plain class, not a `BaseTool` subclass

**Original:**
```python
class FinancialDocumentTool():
    async def read_data_tool(path='data/sample.pdf'):
        docs = Pdf(file_path=path).load()
```
**Fixed:**
```python
class FinancialDocumentTool(BaseTool):
    name: str = "Financial Document Reader"
    description: str = "Reads and extracts text from a financial PDF document."

    def _run(self, path: str = "data/sample.pdf") -> str:
        with pdfplumber.open(path) as pdf:
            ...
```
**Why:** CrewAI requires tools to extend `BaseTool` and implement `_run()` (synchronous). The original used `async def` with no base class — incompatible with CrewAI's tool system.

---

#### Bug 15 — Used undefined `Pdf` class

**Original:**
```python
docs = Pdf(file_path=path).load()
```
**Fixed:**
```python
import pdfplumber
with pdfplumber.open(path) as pdf:
    for page in pdf.pages:
        content = page.extract_text()
```
**Why:** `Pdf` was never imported and doesn't exist in this codebase. `pdfplumber` is the correct library for PDF text extraction here.

---

#### Bug 16 — `read_data_tool` was `async` — incompatible with CrewAI

**Original:**
```python
async def read_data_tool(path='data/sample.pdf'):
```
**Fixed:**
```python
def _run(self, path: str = "data/sample.pdf") -> str:
```
**Why:** CrewAI's `BaseTool` expects a synchronous `_run()` method. An `async` function here would cause the tool to silently fail or return a coroutine object instead of actual text.

---

### `main.py`

---

#### Bug 17 — `document_content` never passed to the crew

**Original:**
```python
def run_crew(query: str, file_path: str="data/sample.pdf"):
    ...
    result = financial_crew.kickoff({'query': query})
```
**Fixed:**
```python
def run_crew(query: str, file_path: str):
    document_text = FinancialDocumentTool()._run(path=file_path)
    result = financial_crew.kickoff({
        "query": query,
        "document_content": document_text
    })
```
**Why:** The task description uses `{document_content}` as a template variable but the original `kickoff()` call only passed `query`. The PDF content was never actually sent to the agent, so it was analyzing nothing.

---

#### Bug 18 — Route function name conflict

**Original:**
```python
from task import analyze_financial_document   # imported name

@app.post("/analyze")
async def analyze_financial_document(...):    # same name — overwrites the import!
```
**Fixed:**
```python
from task import analyze_financial_document   # keep import

@app.post("/analyze")
async def analyze_document_sync(...):         # different function name
```
**Why:** Defining a function with the same name as an import silently overwrites it. When `run_crew()` later tries to use `analyze_financial_document` as a CrewAI Task, it gets the FastAPI route function instead — causing a crash.

---

### `requirements.txt`

---

#### Bug 19 — `pdfplumber` missing

**Original:** `pdfplumber` was used in `tools.py` but not listed in `requirements.txt`.

**Fixed:** Added `pdfplumber` to `requirements.txt`.

---

#### Bug 20 — `python-multipart` missing

**Original:** FastAPI file uploads require `python-multipart` but it was not listed.

**Fixed:** Added `python-multipart` to `requirements.txt`.

---

## New Files Created

### `database.py` *(Bonus — Database Integration)*

Implements persistent storage using **SQLAlchemy + SQLite**.

- Defines two tables: `analysis_results` (stores every analysis request) and `users`
- `analysis_results` stores: `task_id`, `filename`, `query`, `status`, `analysis`, `error_message`, `created_at`, `started_at`, `completed_at`, `duration_seconds`
- Provides CRUD helper functions: `create_analysis_record`, `update_analysis_status`, `get_analysis_by_task_id`, `get_all_analyses`, `get_analyses_by_status`
- SQLite is used — zero configuration, no server needed, auto-creates `financial_analyzer.db` on first run

---

### `celery_worker.py` *(Bonus — Queue Worker Model)*

Implements async task processing using **Celery + Redis**.

- Defines `analyze_document_task` — a Celery task that runs the CrewAI analysis in the background
- Updates the database record at each stage: `pending → processing → completed/failed`
- Handles retries (up to 2 times with 10s delay) on failure
- Cleans up uploaded PDF after processing
- Configured with `sys.path` fix for Windows compatibility

---

## Project Structure

```
financial-document-analyzer/
├── main.py              # FastAPI app — all API endpoints (fixed + extended)
├── agents.py            # CrewAI agents (all bugs fixed)
├── task.py              # CrewAI tasks (all bugs fixed)
├── tools.py             # PDF reader + analysis tools (all bugs fixed)
├── database.py          # SQLAlchemy models + DB helpers (NEW)
├── celery_worker.py     # Celery async task worker (NEW)
├── requirements.txt     # Dependencies (updated)
├── .env.example         # Environment variables template (NEW)
├── data/                # Temp folder for uploaded PDFs (auto-created)
└── financial_analyzer.db  # SQLite database (auto-created on first run)
```

---

## Setup & Installation

### Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.10+ | Use existing virtualenv |
| Redis | See install steps below |

### Step 1 — Install Redis on Windows

**Option A — Memurai** *(easiest)*
- Download from: https://www.memurai.com/
- Install — it runs automatically as a Windows service

**Option B — WSL**
```bash
sudo apt update && sudo apt install redis-server
sudo service redis-server start
redis-cli ping   # Should print: PONG
```

**Option C — Docker**
```bash
docker run -d -p 6379:6379 --name redis redis:alpine
```

### Step 2 — Activate your virtualenv

```bash
.\venv\Scripts\activate
```

### Step 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Set up environment variables

```bash
copy .env.example .env
```

Edit `.env` and fill in your `SERPER_API_KEY` if using web search.

---

## Running the Application

### Terminal 1 — Start FastAPI server

```bash
python -m uvicorn main:app --reload --port 8001
```

API live at: **http://localhost:8001**  
Interactive docs at: **http://localhost:8001/docs**

### Terminal 2 — Start Celery worker *(for async endpoint)*

```bash
cd path\to\your\project
celery -A celery_worker worker --loglevel=info --concurrency=2 -P threads
```

> **`-P threads`** is required on Windows — the default prefork pool does not work on Windows.  
> **`--concurrency=2`** is recommended for machines with limited RAM.

### Sync-only mode *(no Redis needed)*

Just start the FastAPI server and use `POST /analyze` only.

---

## API Documentation

Full interactive docs available at: **http://localhost:8001/docs**

---

### `GET /`
Health check.

**Response:**
```json
{"message": "Financial Document Analyzer API is running"}
```

---

### `POST /analyze` — Synchronous Analysis

Analyzes a document and waits for the result before responding.

**Request:** `multipart/form-data`

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `file` | PDF | ✅ | Financial PDF document |
| `query` | string | ❌ | Analysis question |

**Response:**
```json
{
  "status": "completed",
  "task_id": "abc-123",
  "query": "What is the revenue trend?",
  "analysis": "Financial Analysis Summary:\n- Total Revenue: 22,496 million USD\n...",
  "file_processed": "TSLA-Q2-2025-Update.pdf"
}
```

**Example:**
```bash
curl -X POST http://localhost:8001/analyze \
  -F "file=@TSLA-Q2-2025-Update.pdf" \
  -F "query=What is the total revenue and net income?"
```

---

### `POST /analyze/async` — Asynchronous Analysis *(requires Redis + Celery)*

Submits document for background processing and returns `task_id` immediately.

**Response:**
```json
{
  "status": "queued",
  "task_id": "def-456",
  "message": "Poll GET /task/{task_id} for result.",
  "poll_url": "/task/def-456",
  "file_received": "TSLA-Q2-2025-Update.pdf"
}
```

---

### `GET /task/{task_id}` — Poll Task Status

Check the status and result of an async task.

| Status | Meaning |
|--------|---------|
| `pending` | Queued, not yet started |
| `processing` | Worker is running the analysis |
| `completed` | Done — result available |
| `failed` | Error occurred — see `error_message` |

**Response (completed):**
```json
{
  "task_id": "def-456",
  "status": "completed",
  "analysis": "Financial Analysis Summary:\n...",
  "created_at": "2026-02-27T03:06:16",
  "started_at": "2026-02-27T03:06:49",
  "completed_at": "2026-02-27T03:07:20",
  "duration_seconds": 31.49
}
```

---

### `GET /history` — List All Analyses

Browse past analysis requests stored in the database.

| Param | Type | Default | Description |
|-------|------|---------|-------------|
| `skip` | int | 0 | Pagination offset |
| `limit` | int | 20 | Records per page (max 100) |
| `status` | string | null | Filter by status |

```bash
curl "http://localhost:8001/history?limit=10&status=completed"
```

---

### `GET /history/{task_id}` — Get Specific Analysis

```bash
curl http://localhost:8001/history/abc-123
```

---

### `DELETE /history/{task_id}` — Delete a Record

```bash
curl -X DELETE http://localhost:8001/history/abc-123
```

---

### `GET /stats` — Summary Statistics

```json
{
  "total_analyses": 5,
  "by_status": {
    "completed": 4,
    "failed": 1
  },
  "avg_duration_seconds": 28.3
}
```

---

## Architecture Overview

```
                    ┌──────────────────────────────────┐
                    │        FastAPI Server            │
                    │          (main.py)               │
                    │                                  │
      Upload PDF ──▶│  POST /analyze      (sync)       │──▶ Run CrewAI ──▶ Return result
                    │  POST /analyze/async (async)     │──▶ Push to Redis Queue
                    │  GET  /task/{id}                 │──▶ Read from SQLite DB
                    │  GET  /history                   │──▶ Read from SQLite DB
                    │  GET  /stats                     │──▶ Read from SQLite DB
                    └──────────────┬───────────────────┘
                                   │ push task
                                   ▼
                          ┌─────────────────┐
                          │   Redis Queue   │
                          └────────┬────────┘
                                   │ consume task
                                   ▼
                    ┌──────────────────────────────────┐
                    │       Celery Worker              │
                    │    (celery_worker.py)            │
                    │                                  │
                    │  1. Mark DB → processing         │
                    │  2. Extract PDF text             │
                    │  3. Run CrewAI analysis          │
                    │  4. Save result → SQLite DB      │
                    └──────────────────────────────────┘
                                   │
                                   ▼
                    ┌──────────────────────────────────┐
                    │      SQLite Database             │
                    │   (financial_analyzer.db)        │
                    │                                  │
                    │  Table: analysis_results         │
                    │  Table: users                    │
                    └──────────────────────────────────┘
```

---

## Troubleshooting

**`redis.exceptions.ConnectionError`**
→ Redis is not running. Start Memurai or run `sudo service redis-server start` in WSL.

**`ModuleNotFoundError: No module named 'database'`** in Celery worker
→ Make sure you `cd` into the project folder before starting the worker.

**`POST /analyze/async` returns 503**
→ Redis is not running. Use `POST /analyze` instead (sync mode).

**Celery on Windows — `ValueError` or worker won't start**
→ Always use `-P threads` flag: `celery -A celery_worker worker -P threads`

**`DeprecationWarning: on_event is deprecated`**
→ This is a harmless warning from FastAPI. The app works correctly regardless.