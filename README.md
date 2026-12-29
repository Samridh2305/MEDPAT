# MEDPAT Report Helper

MEDPAT is a RAG prototype that helps users understand uploaded medical test reports in simple language.

It combines:

- report text extraction from PDF, image, or text files
- retrieval from a small medical lab-test knowledge base stored in ChromaDB
- deep-learning embeddings with `sentence-transformers/all-MiniLM-L6-v2`
- an LLM answer layer using OpenAI

This project is educational only. It must not be used as a diagnosis or replacement for professional medical care.

## Quick start

You need Python 3.12 and Node.js 20.19+ or 22.12+. Run these from the project folder.

macOS / Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/setup_openmp_macos.py   # macOS only; not needed if you have libomp
cp .env.example .env                   # then add your OPENAI_API_KEY
alembic upgrade head
uvicorn main:app --reload
```

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env            # then add your OPENAI_API_KEY
alembic upgrade head
uvicorn main:app --reload
```

The first start downloads two small language models from Hugging Face. API docs are at `http://127.0.0.1:8000/docs`.

In a second terminal, start the web page at `http://localhost:5173`:

```bash
cd frontend
npm install
npm run dev
```

Photos and scanned PDFs (up to 20 scanned pages) also need the [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) program. OCR can misread digits, so check the values against the report.

## Settings

Settings are read from `.env`. All are optional except `OPENAI_API_KEY`, which uploads need to extract lab values and questions need for answers.

| Setting | Default |
|---|---|
| `OPENAI_API_KEY` | none |
| `OPENAI_MODEL` | `gpt-4.1-mini` |
| `OPENAI_EXTRACTION_MODEL` | same as `OPENAI_MODEL` |
| `DATABASE_URL` | a local SQLite file, `medpat.db` |
| `CORS_ALLOW_ORIGINS` | `http://localhost:5173`, the web page's address |
| `COOKIE_SECURE` | `false`; set to `true` when served over https |

To use SQL Server, install Microsoft's ODBC Driver 18 (on macOS, also unixODBC), set `DATABASE_URL` as shown in `.env.example`, and run `alembic upgrade head`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a temporary database and never call OpenAI.

## Accounts

Every report belongs to the account that uploaded it, and nobody else can open it. Sign-in lasts 7 days. After updating from a version without accounts, run `alembic upgrade head`; reports saved before then have no owner and can no longer be opened.

There is no password reset or email confirmation yet.

## API endpoints

### Sign in

All report endpoints need a signed-in user, and return 401 otherwise. Register once (or use `/auth/login` later) and keep the cookie for the other requests:

```powershell
curl.exe -c cookies.txt -X POST "http://127.0.0.1:8000/auth/register" `
  -H "Content-Type: application/json" `
  -d "{\"email\":\"you@example.com\",\"password\":\"at-least-8-characters\"}"
```

`/auth/me` returns the signed-in user and `/auth/logout` ends the session. The cookie file gives access to your reports: do not share or commit it.

### Upload a report

```powershell
curl.exe -b cookies.txt -X POST "http://127.0.0.1:8000/reports" `
  -F "file=@examples/sample_cbc_report.txt"
```

Response:

```json
{
  "report_id": "generated_id",
  "filename": "sample_cbc_report.txt",
  "extracted_values": [
    {"raw_name": "Glycated Hemoglobin", "normalized_name": "HbA1c", "value": 7.4, "unit": "%", "reference_range": "4.0 - 5.6", "range_status": "high"}
  ],
  "extraction_error": null
}
```

`range_status` compares a result with the range printed on the report: `low`, `normal` or `high`. It is `null` when there is no range or it is ambiguous, such as separate ranges for men and women.

If the lab values cannot be read, the report is still saved and `extraction_error` says why. Files must be PDF, PNG, JPG or TXT, up to 10 MB. Others are rejected with a `detail` message: 413 (too large), 415 (wrong type), 422 (unreadable, no text, or too many scanned pages) or 503 (Tesseract is not installed).

### Saved reports

- `GET /reports` lists your reports, newest first.
- `GET /reports/{report_id}` opens one, in the same form as the upload response.
- `DELETE /reports/{report_id}` permanently deletes one and its lab values.

### Ask a question

```powershell
curl.exe -b cookies.txt -X POST "http://127.0.0.1:8000/questions" `
  -H "Content-Type: application/json" `
  -d "{\"report_id\":\"generated_id\",\"question\":\"Explain this report simply\"}"
```

### Estimate disease risk

```powershell
curl.exe -b cookies.txt -X POST "http://127.0.0.1:8000/reports/generated_id/predict" `
  -H "Content-Type: application/json" `
  -d "{\"age\":50,\"sex\":\"female\",\"systolic_bp\":118,\"diastolic_bp\":76}"
```

Blood pressure is optional. `diabetes_risk` is `null` without HbA1c or glucose, and `kidney` is `null` without creatinine or a urine albumin/creatinine ratio. `unusable_labs` lists results that were left out because their unit or value was not recognised.

Kidney results are not a prediction: they are the standard CKD-EPI 2021 eGFR and KDIGO categories. The two percentages are rough, and a low score does not rule anything out. On held-out patients (AUC: 0.5 is guessing, 1.0 is perfect):

| Model | AUC |
|---|---|
| Diabetes, with HbA1c | 0.95 |
| Diabetes, with glucose only | 0.90 |
| Hypertension, with blood pressure | 0.79 |
| Hypertension, without blood pressure | 0.76 |

To retrain the models, run `python -m ml.training.train_diabetes` and `python -m ml.training.train_hypertension`.

## Project structure

```text
main.py               FastAPI app and API endpoints
common/               Settings, logging, and lab test names
db/, alembic/         Database tables and migrations
extraction/           Lab value extraction and test-name matching
llm/                  OpenAI client and prompts
medpat/               Report reading, storage, and knowledge-base search
ml/services/          Unit conversion, model features, and prediction
ml/scripts/, ml/training/  Dataset building and model training
knowledge_base/       Medical reference notes used to answer questions
frontend/             React web page
examples/             Made-up sample report
tests/                Automated tests
```
