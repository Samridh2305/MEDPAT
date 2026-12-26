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

Reading reports from images also needs the [Tesseract](https://tesseract-ocr.github.io/) program. Scanned PDFs are not supported yet.

## Settings

Settings are read from `.env`. All are optional except `OPENAI_API_KEY`, which uploads need to extract lab values and questions need for answers.

| Setting | Default |
|---|---|
| `OPENAI_API_KEY` | none |
| `OPENAI_MODEL` | `gpt-4.1-mini` |
| `OPENAI_EXTRACTION_MODEL` | same as `OPENAI_MODEL` |
| `DATABASE_URL` | a local SQLite file, `medpat.db` |

To use SQL Server, install Microsoft's ODBC Driver 18 (on macOS, also unixODBC), set `DATABASE_URL` as shown in `.env.example`, and run `alembic upgrade head`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use a temporary database and never call OpenAI.

## API endpoints

### Upload a report

```powershell
curl.exe -X POST "http://127.0.0.1:8000/reports" `
  -F "file=@examples/sample_cbc_report.txt"
```

Response:

```json
{
  "report_id": "generated_id",
  "filename": "sample_cbc_report.txt",
  "extracted_values": [
    {"raw_name": "Glycated Hemoglobin", "normalized_name": "HbA1c", "value": 7.4, "unit": "%"}
  ]
}
```

### Ask a question

```powershell
curl.exe -X POST "http://127.0.0.1:8000/questions" `
  -H "Content-Type: application/json" `
  -d "{\"report_id\":\"generated_id\",\"question\":\"Explain this report simply\"}"
```

### Estimate disease risk

```powershell
curl.exe -X POST "http://127.0.0.1:8000/reports/generated_id/predict" `
  -H "Content-Type: application/json" `
  -d "{\"age\":50,\"sex\":\"female\",\"systolic_bp\":118,\"diastolic_bp\":76}"
```

Blood pressure is optional. A score is `null` when the report lacks the labs it depends on: HbA1c or glucose for diabetes, creatinine or urine albumin/creatinine ratio for kidney disease. `unusable_labs` lists results that were left out because their unit or value was not recognised.

The scores are rough. On held-out data the kidney model finds only about 1 in 5 cases, so a low score does not rule anything out.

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
