<h1 align="center">📚 Document RAG Assistant</h1>

<p align="center">
  <strong>Ask questions about your own documents and get answers that show their sources.</strong>
</p>

<p align="center">
  <a href="https://github.com/HarshSrivastava77/Document-RAG-Assistant/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/HarshSrivastava77/Document-RAG-Assistant/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white">
  <img alt="Qdrant" src="https://img.shields.io/badge/Vectors-Qdrant-DC244C">
  <img alt="Groq" src="https://img.shields.io/badge/LLM-Groq-F55036">
  <img alt="Docker" src="https://img.shields.io/badge/Run%20with-Docker-2496ED?logo=docker&logoColor=white">
</p>

![The Context desk interface with two indexed documents and a question](assets/screenshot.png)

Upload PDF, Word, Markdown or text files, then ask questions in plain language. The
app finds the most relevant passages and writes an answer with the file and page each
one came from. (Word, Markdown and text files count as a single page.)

> **What stays on your machine:** your files, the embeddings and the search. Only your
> question and the passages it matches are sent to Groq to write the answer, so that
> step needs internet access and a Groq API key.

## Features

- **Cited answers**: every response lists the file, page and similarity score it used
- **Local embeddings**: `BAAI/bge-small-en-v1.5` runs on your CPU, with no embedding API
- **PDF, DOCX, Markdown and text**, up to 25 MB per file, including tables in Word files
- **Safe updates**: uploading a file again replaces its old version without duplicates
- **Streaming**: answers appear as they are written
- **One command to start**: API, vector database and web interface run in Docker Compose
- **Tested**: linting, type checks and tests run on every push

## How it works

```mermaid
flowchart TD
    subgraph ING["1. Add documents"]
        A[Upload file] --> B[Extract text] --> C[Split into chunks] --> D[BGE embeddings]
    end
    subgraph ASK["2. Ask questions"]
        E[Question] --> F[BGE embedding] --> G[Find the closest chunks] --> H[Build prompt] --> I[Groq writes the answer] --> J[Answer + citations]
    end
    D -- store --> Q[(Qdrant)]
    Q -- search --> G
```

## Quick start

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker
with Compose 2.24 or newer) and a free [Groq API key](https://console.groq.com/keys).

**1. Get the project**

```bash
git clone https://github.com/HarshSrivastava77/Document-RAG-Assistant.git
cd Document-RAG-Assistant
```

**2. Create your settings file.** Run the line for your system:

| System | Command |
|---|---|
| macOS / Linux | `cp .env.example .env` |
| Windows PowerShell | `Copy-Item .env.example .env` |
| Windows Command Prompt | `copy .env.example .env` |

Open `.env` and set `GROQ_API_KEY`. The other values work as they are.

**3. Start it**

```bash
docker compose up -d --build
```

The first build downloads PyTorch and the embedding model, so it can take 10 minutes or
more. Later starts take seconds.

**4. Check it**

```bash
docker compose ps
```

All three containers should become `healthy`, which can take up to 90 seconds.

**5. Use it.** Open **<http://localhost:8000>**, upload a document, wait for **indexed**,
and ask a question.

| Address | What it is |
|---|---|
| <http://localhost:8000> | Main web interface |
| <http://localhost:8000/docs> | Interactive API documentation |
| <http://localhost:6333/dashboard> | Qdrant dashboard |
| <http://localhost:8501> | Alternative Streamlit interface |

The app has no login, so these addresses only work on your own computer. To allow other
computers to reach the app, set `RAG_BIND_ADDRESS=0.0.0.0` in `.env`.

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Status of the API and Qdrant; returns `503` if Qdrant is down |
| `POST` | `/ingest` | Add uploaded files, or a folder |
| `POST` | `/query` | Ask a question |
| `DELETE` | `/collection` | Delete **all** indexed documents |

On Windows PowerShell, use `curl.exe` instead of `curl`.

**Add files**

```bash
curl -X POST http://localhost:8000/ingest -F "files=@manual.pdf" -F "files=@notes.md"
```

**Add a whole folder.** Put the files in `data/`, which the container sees as `imports`:

```bash
curl -X POST http://localhost:8000/ingest -F "folder_path=imports"
```

**Ask a question**

```bash
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the warranty period?", "top_k": 5}'
```

<details>
<summary>The same question in Windows PowerShell</summary>

```powershell
$body = @{ question = "What is the warranty period?"; top_k = 5 } | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/query" -Method POST `
    -ContentType "application/json" -Body $body
```

</details>

Example of the response format:

```json
{
  "answer": "The warranty period is two years.",
  "citations": [{ "filename": "manual.pdf", "page": 12, "score": 0.81 }]
}
```

| Request field | Meaning |
|---|---|
| `question` | Required, up to 10,000 characters |
| `top_k` | How many chunks to use (default 5) |
| `score_threshold` | Ignore chunks below this similarity, from 0 to 1 |
| `source` | Search only this file name |
| `stream` | `true` returns server-sent events: `token` events, then one `citations` event |

## Configuration

Set these in `.env`, then run `docker compose up -d` again.
[`.env.example`](.env.example) lists every setting.

| Variable | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | none | Required to write answers |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `120` | Characters per chunk, and shared between neighbours |
| `RETRIEVAL_TOP_K` | `5` | Chunks used per answer |
| `LLM_TEMPERATURE` | `0.1` | Higher values give more varied answers |
| `LLM_MAX_TOKENS` | `1200` | Maximum answer length |
| `MAX_UPLOAD_BYTES` | `26214400` | Upload limit of the API (25 MB); the web pages have their own 25 MB limit |
| `RAG_API_PORT` / `RAG_UI_PORT` | `8000` / `8501` | Ports on your computer |
| `RAG_BIND_ADDRESS` | `127.0.0.1` | Who can connect; see the note above |

New chunk settings only apply to documents you upload afterwards.

<details>
<summary>Using Qdrant Cloud</summary>

The API accepts `QDRANT_URL` and `QDRANT_API_KEY` for a hosted cluster. Docker Compose
always uses its own Qdrant container and ignores `QDRANT_URL`, so this applies when you
run the API another way, such as local development.

</details>

## Troubleshooting

<details>
<summary><code>no configuration file provided</code></summary>

Run the command from the project folder, which contains `docker-compose.yml`.

</details>

<details>
<summary><code>port is already allocated</code></summary>

Another program uses the port. List the containers and their ports:

```bash
docker ps --format "table {{.Names}}\t{{.Ports}}"
```

Stop the other container, or give this app different ports in `.env`:

```env
RAG_API_PORT=8001
RAG_UI_PORT=8502
RAG_QDRANT_HTTP_PORT=6343
RAG_QDRANT_GRPC_PORT=6344
```

</details>

<details>
<summary>Invalid API key, or no answer</summary>

Correct `GROQ_API_KEY` in `.env`, without quotes or spaces, then recreate the API:

```bash
docker compose up -d --force-recreate api
```

</details>

<details>
<summary>The API is unhealthy</summary>

Read its log:

```bash
docker compose logs api --tail=100
```

</details>

## Local development

You need Python 3.11. Start only the database, and stop the `api` container first if it
is running, because both use port 8000:

```bash
docker compose stop api ui
docker compose up -d qdrant
```

Create the environment with `py -3.11 -m venv .venv` on Windows or
`python3.11 -m venv .venv` elsewhere, activate it, and run
`pip install -r requirements.txt`. Then change these values in `.env`:

```env
QDRANT_URL=http://localhost:6333
EMBEDDING_LOCAL_FILES_ONLY=false
EMBEDDING_CACHE_DIR=./model_cache
```

Start the API:

```bash
uvicorn app.main:app --reload
```

To index a folder without the API, run `python -m scripts.ingest_documents data`.

### Quality checks

```bash
ruff check app tests scripts ui
black --check app tests scripts ui
mypy app --ignore-missing-imports
pytest -q
```

The tests replace the embedding model and Groq with fakes and use an in-memory Qdrant,
so they need no API key, model download or running database.

## Stop or reset

```bash
docker compose down             # stop, and keep your documents
docker compose down --volumes   # stop, and permanently delete them
```

## Project structure

```text
Document-RAG-Assistant/
├── app/
│   ├── core/             # Loading, chunking, embedding, search and answers
│   ├── static/           # Web interface
│   ├── utils/            # Uploads and error handling
│   ├── api_routes.py     # HTTP endpoints
│   ├── config_settings.py
│   └── main.py
├── data/                 # Folder for batch import
├── deployment/           # AWS templates
├── docker/               # Dockerfiles
├── scripts/              # Command-line ingestion
├── tests/
├── ui/                   # Streamlit interface
└── docker-compose.yml
```

## Deployment

`deployment/` contains templates for EC2 with Docker Compose and for ECS Fargate. Replace
the placeholder values before using them. The ECS workflow only runs when started
manually from the Actions tab.

Both create AWS resources that cost money, so set a budget alert first. The app has no
login: put authentication in front of it before making it public.

## Author

**Harsh Srivastava** · [@HarshSrivastava77](https://github.com/HarshSrivastava77)
