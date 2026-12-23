# 🧠 Enterprise AI Knowledge Engine

Upload company documents and ask questions about them. Each answer shows the exact text it comes from, with the file name and page.

## What it does

- Reads PDF, Word (with tables) and text files, up to 20 MB each.
- Finds the right parts by meaning, not only by the same words. "How much vacation do I have?" finds "25 days of paid leave".
- Answers only from the documents and numbers its sources. Under each answer you can read those parts.
- Refuses the same file twice, and replaces a file when you upload a new version with the same name.
- Is protected with a password. Without it, nobody can read, add or delete documents.

## How it works

```mermaid
graph LR
    A[Page<br>Streamlit] --> B[API<br>FastAPI]
    B --> C[(PostgreSQL<br>with pgvector)]
    B --> D[AI model<br>on Groq]
```

1. The API cuts each document into overlapping parts of up to 900 characters.
2. A small model (`all-MiniLM-L6-v2`) runs inside the API and turns each part into 384 numbers. PostgreSQL stores them with an HNSW index.
3. For a question, the 5 closest parts go to `openai/gpt-oss-120b` on Groq, which writes the answer.

## Start it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and a [Groq API key](https://console.groq.com/keys).

1. Download the project:

   ```bash
   git clone https://github.com/sadsunsuf-lgtm/-Enterprise-AI-Knowledge-Engine.git ./knowledge-engine
   cd knowledge-engine
   ```

2. Copy `.env.example` to `.env` and fill in the three values.
3. Start everything. The first time takes several minutes:

   ```bash
   docker compose up --build
   ```

4. Open http://localhost:8501 and enter your `APP_PASSWORD`.

The documents stay saved when you stop the project with `docker compose down`.

## Settings

| Setting in `.env` | What it does |
| :--- | :--- |
| `GROQ_API_KEY` | The AI model runs on Groq |
| `APP_PASSWORD` | Opens the page. At least 8 characters |
| `DB_PASSWORD` | The database password. Choose it before the first start, because the database keeps the first one |
| `GROQ_MODEL` | Optional, another [model on Groq](https://console.groq.com/docs/models). Groq retires models from time to time |

## Privacy and limits

- Files and their text are stored in your own database. The parts that fit a question are sent to Groq, so don't use documents that may not leave your company.
- The page is open only on your own computer. Before you put it on a network, add HTTPS in front of it.
- There is one password for everyone. There are no separate users or rights.
- Scanned PDFs without text can't be read.
- AI can make mistakes. Check important answers in the source text.

## Work on the code

Start only the database with Docker, and the rest with Python 3.11:

```bash
docker compose up -d db
python -m venv .venv
.venv\Scripts\activate        # Mac or Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Then run each of these in its own terminal:

```bash
cd backend && uvicorn main:app --reload
cd frontend && streamlit run app.py
```

The API has its own page at http://localhost:8000/docs.

Run the tests while the database is on. They use a separate database and stand-ins for the AI, so your documents are safe:

```bash
pip install pytest httpx
pytest
```

## Files

- `backend/`: the API. `main.py` has the routes, `documents.py` reads files, `ai_utils.py` talks to the AI models.
- `frontend/app.py`: the page.
- `docker-compose.yml`: starts the database, the API and the page together.
- `tests/`: the tests.
