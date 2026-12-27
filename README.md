# Zippto Night Owl
Zippto Night Owl is a full-stack data application for measuring whether late-night grocery orders create or destroy margin.

## Stack

- Backend: Python, FastAPI, DuckDB, pandas, SciPy
- Frontend: React, Vite, Recharts, Tailwind

## Windows

```powershell
py -m venv .venv
& .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m uvicorn backend.main:app --reload --port 8000

cd frontend
npm install
npm run dev
```

Open the frontend at `http://localhost:5173` and the API at `http://localhost:8000/docs`.

## macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python -m uvicorn backend.main:app --reload --port 8000

cd frontend
npm install
npm run dev
```

## Tests

```bash
pytest -q
```

The tests verify delivered orders, night share, period margins, duplicate/UTC counts, experiment averages, and API availability.

The 12 numbered business questions and their SQL are maintained in `questions.sql` and served by `GET /answers`.

Automatic PDF email report:

Set these environment variables before starting the backend:

    ZIPPTO_REPORT_RECIPIENTS=user@example.com,team@example.com
    ZIPPTO_SMTP_HOST=smtp.example.com
    ZIPPTO_SMTP_PORT=587
    ZIPPTO_SMTP_USERNAME=user@example.com
    ZIPPTO_SMTP_PASSWORD=your-app-password
    ZIPPTO_SMTP_FROM=user@example.com
    ZIPPTO_REPORT_SUBJECT=Zippto Night Owl Report
    ZIPPTO_SMTP_SSL=false

The configured report is generated and emailed once per browser session when the app loads.
Streamlit secrets can be used instead of environment variables; their names should match the variables above.

Daily scheduled PDF email (Windows):

1. Set the SMTP environment variables for the current PowerShell session.
2. Run:

    powershell -ExecutionPolicy Bypass -File .\setup_daily_report.ps1 -Time 09:00

The setup script saves those values for your Windows user and registers a daily Task Scheduler job.
To test delivery manually:

    .\.venv\Scripts\python.exe email_report.py --send

Docker deployment:

Build and start the public local-server deployment:

    docker compose up --build -d

Open:

    http://localhost:8000

API documentation:

    http://localhost:8000/docs

For access from another device on the network, open port 8000 on the Windows host firewall
and use the host machine's local IP address, for example http://192.168.1.50:8000.
SMTP environment variables can be supplied in the shell or in a Compose `.env` file.

OpenAI RAG:

Set these environment variables before starting the backend or container:

```text
OPENAI_API_KEY=your-api-key
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini
```

The sidebar "Ask Zippto" chat indexes project Markdown documents and dataset summaries using OpenAI embeddings.
