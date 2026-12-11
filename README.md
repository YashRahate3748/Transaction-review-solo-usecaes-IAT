# Bank transaction explanation demo

A simple browser app for two cases: a transfer fee deduction and a credit that reverses a failed transfer. All account records and bank policies in this project are synthetic.

## What goes into Oracle

- `BANK_ACCOUNTS`, `BANK_TRANSACTIONS`, and `BANK_EVENTS` hold the structured demo records.
- `BANK_POLICY_CHUNKS` holds the PDF text chunks, original filenames and page numbers, applicability metadata, and vector embeddings. The original PDFs stay in `data/policies/`.
- Review drafts, evidence snapshots, and approvals are saved locally in `runtime/reviews.sqlite3`. The app is a loopback demo with an officer label, not an authenticated multi-user system.

## 1. Prerequisites

- Python 3.12 and access to an approved Oracle IAT Python package repository.
- Oracle Database 26ai Free and SQL*Plus, with the local database and listener running.
- Ollama running locally.

Extract the ZIP. Open PowerShell inside `bank-transaction-review`, next to `agent.yaml`.

If you already have the reference helpdesk environment, use the same interpreter:

```powershell
$python = "$env:USERPROFILE\Desktop\IAT\.venv\Scripts\python.exe"
& $python --version
& $python -m pip check
```

For a fresh environment use Python 3.12 and install `requirements.txt` using your approved internal Oracle IAT package index and dependency repositories.

```powershell
py -3.12 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python -m pip install -r requirements.txt
& $python -m pip check
```

The project keeps the reference models:

```powershell
ollama pull qwen3-embedding:0.6b
ollama pull qwen3:4b-instruct
```

## 2. Create the Oracle schema and seed the data

Connect to your local pluggable database. Substitute your service name if it is not `FREEPDB1`. SQL*Plus prompts for the SYSTEM password.

```powershell
sqlplus -L "system@//localhost:1521/FREEPDB1"
```

At the SQL prompt choose a password for the app user and replace the placeholder below. If the dedicated user already exists, reuse it.

```sql
SHOW CON_NAME
CREATE USER bank_demo IDENTIFIED BY "YOUR_LOCAL_PASSWORD"
    DEFAULT TABLESPACE users QUOTA 100M ON users;
GRANT CREATE SESSION, CREATE TABLE TO bank_demo;
EXIT
```

From the project folder, connect as the app user:

```powershell
sqlplus -L "bank_demo@//localhost:1521/FREEPDB1"
```

```sql
@sql/01_schema.sql
@sql/02_seed.sql
@sql/03_inspect.sql
EXIT
```

Create your local app settings:

```powershell
Copy-Item .env.example .env
notepad .env
```

Use the password you assigned to `bank_demo`. Keep `.env` out of shared copies.

## 3. Ingest the included policy PDFs

```powershell
& $python -m ingestion.run
```

The supplied selectable-text PDFs are already listed in `ingestion.yaml`. The ingestion command builds all embeddings before replacing the policy index. It does not change the transaction tables. For this demo, keep one applicable policy document per case, product, and date range. The fee rule expects the text marker `Fee rate: 1.00%`; if you edit the rate, keep the same marker format. After changing a PDF or the embedding model, rebuild the policy index.

## 4. Start the browser app

```powershell
& $python -m uvicorn service.app:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

| Test | Input and expected behavior |
| --- | --- |
| Fee | Account A100, entry TX101. Ask why INR 5 was deducted. The evidence links TX100, an INR 500 transfer, to the 1% rule in transfer-fee.pdf. |
| Reversal | Account A100, entry TX201. Ask why the transfer was reversed. The evidence links TX200 and failed event EV200 to the INR 1,200 credit and the policy on page 1. |
| Unrelated | Ask for a recipe. The app redirects you to questions about the transfer fee or reversal. |
| Missing evidence | Ask why the original transfer failed, when the funds became spendable, or whether the fee can be waived. The documents and records do not supply these answers. |
| Officer review | Inspect a draft using its review ID. Show approved refuses before approval. Enter an officer name, optionally edit the draft, approve, then show approved again. |

## Read the implementation in order

1. **SQL.** `sql/01_schema.sql` defines storage and `sql/02_seed.sql` inserts four linked mock entries plus events. `sql/03_inspect.sql` lets you see what was seeded and check vector dimensions after indexing.
2. **IAT Ingestion SDK.** `ingestion/run.py` uses IAT PDFParser and RecursiveChunker on the mock policies. `ingestion.yaml` supplies the documents, dates, product, and embedding settings.
3. **MCP and IAT Retrieval SDK.** `mcp_transactions.py` exposes one read-only tool, `get_transaction`, over local stdio. The IAT workflow calls the tool before asking the model. `retrieval/search.py` uses IATRAGRetriever to search the policy index with case, product, and date filters.
4. **IAT Agent SDK.** `agent.yaml` registers a workflow and the local Ollama model. `agent/nodes.py` builds plain-language candidate sentences from corroborated evidence. Ollama assembles the draft by selecting candidate IDs. Python renders the approved sentence text and its real citations. The model cannot introduce a new claim by returning its own prose.
5. **IAT Service SDK.** `service/app.py` registers draft and review routes and serves the single HTML page. The page uses plain JavaScript to call those routes. `review_store.py` enforces the transition from draft to approved.

Officer-edited wording is the officer's responsibility. The model's candidate checks apply to automatically generated drafts. This local prototype has no customer sending or user authentication.

