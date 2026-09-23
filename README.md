# Offline-Vector RAG Application

A production-oriented RAG application using **FastAPI, local BGE embeddings, Qdrant, Groq, Docker, and a browser UI**.

Documents are chunked, embedded locally, stored in Qdrant, and retrieved at query time. Relevant context is sent to Groq to generate a grounded answer with citations. fileciteturn0file0L5-L13

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[Browser UI]
    UI --> API[FastAPI]
    API --> RAG[RAG Pipeline]

    RAG --> L[Document Loader]
    L --> C[Recursive Chunking]
    C --> E[Local BGE Embeddings]
    E --> Q[(Qdrant)]

    RAG --> R[Retriever]
    R --> Q
    R --> E
    R --> P[Prompt Builder]
    P --> G[Groq]
    G --> API
    API --> UI
```

## RAG Flow

```mermaid
flowchart TD
    A[Document] --> B[Load + Chunk]
    B --> C[BGE Embeddings]
    C --> D[(Qdrant)]

    E[Question] --> F[BGE Embedding]
    F --> G[Retrieve Top-K]
    D --> G
    G --> H[Grounded Prompt]
    H --> I[Groq]
    I --> J[Answer + Citations]
```

## Features

- Local `BAAI/bge-small-en-v1.5` embeddings
- Persistent Qdrant vector storage
- Stable UUIDs for document chunks
- Idempotent re-ingestion using file hash + page + chunk information
- Configurable chunking and retrieval
- FastAPI health, ingestion and query endpoints
- Streaming query support
- Docker Compose deployment
- Optional Streamlit client
- AWS EC2 and ECS deployment paths fileciteturn0file0L61-L65

## Prerequisites

- Docker Desktop / Docker Compose v2
- A valid Groq API key
- Python 3.11 only for local development

The configured Groq model is `openai/gpt-oss-120b`. fileciteturn0file0L69-L77

# Run with Docker

## 1. Clone and enter the project

```powershell
cd C:\Projects\RAG\rag-app
```

## 2. Create `.env`

PowerShell:

```powershell
Copy-Item .env.example .env
```

Set:

```env
GROQ_API_KEY=your_groq_api_key
QDRANT_URL=http://qdrant:6333
```

**Important:** inside Docker, use `qdrant:6333`, not `localhost:6333`. fileciteturn0file0L239-L243

## 3. Start the application

```powershell
docker compose up -d --build
```

The first build downloads the local BGE model into the API image. fileciteturn0file0L103-L107

## 4. Check containers

```powershell
docker compose ps
```

Expected:

```text
rag-app-api-1      Up (healthy)
rag-app-qdrant-1   Up (healthy)
rag-app-ui-1       Up (healthy)
```

## 5. Test the API

```powershell
curl.exe http://localhost:8000/health
```

Expected:

```json
{"status":"ok","qdrant":"ok","embedding_model":"BAAI/bge-small-en-v1.5"}
```

The health endpoint returns HTTP 200 when Qdrant is reachable. fileciteturn0file0L303-L315

## 6. Open the application

Browser UI:

**http://localhost:8000**

FastAPI docs:

**http://localhost:8000/docs**

Qdrant dashboard:

**http://localhost:6333/dashboard**

Optional Streamlit UI:

**http://localhost:8501** fileciteturn0file0L103-L113

# Use the RAG Application

1. Open `http://localhost:8000`
2. Upload a supported document
3. Wait for the document to become **indexed**
4. Ask a question
5. Read the answer and citations

Example:

```text
List all projects mentioned in this resume.
```

## PowerShell query test

```powershell
$body = @{
    question = "List all projects mentioned in this resume"
    top_k = 5
    stream = $false
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://localhost:8000/query" `
    -Method POST `
    -ContentType "application/json" `
    -Body $body
```

The query response contains `answer` and `citations`. fileciteturn0file0L355-L397

# API

## Health

```bash
curl http://localhost:8000/health
```

## Ingest files

```bash
curl -X POST http://localhost:8000/ingest \
  -F "files=@data/manual.pdf" \
  -F "files=@data/notes.md"
```

## Batch ingest

```bash
python -m scripts.ingest_documents data
```

## Query

```json
{
  "question": "What is the warranty period?",
  "top_k": 5,
  "score_threshold": 0.35,
  "stream": false
}
```

## Delete collection

```bash
curl -X DELETE http://localhost:8000/collection
```

The next ingestion/query recreates the collection. fileciteturn0file0L401-L413

# Configuration

Common settings:

| Variable | Default |
|---|---|
| `GROQ_API_KEY` | unset |
| `QDRANT_URL` | `http://qdrant:6333` |
| `QDRANT_COLLECTION` | `documents` |
| `VECTOR_SIZE` | `384` |
| `EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` |
| `EMBEDDING_DEVICE` | `cpu` |
| `CHUNK_SIZE` | `800` |
| `CHUNK_OVERLAP` | `120` |
| `RETRIEVAL_TOP_K` | `5` |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `LLM_TEMPERATURE` | `0.1` |
| `LLM_MAX_TOKENS` | `1200` |
| `RAG_API_PORT` | `8000` |
| `RAG_UI_PORT` | `8501` |

See `.env.example` for the complete configuration list. fileciteturn0file0L221-L295

# Troubleshooting

### `no configuration file provided`

You are in the wrong directory.

```powershell
cd C:\Projects\RAG\rag-app
```

### `port is already allocated`

Check who owns port 8000:

```powershell
docker ps --format "table {{.Names}}\t{{.Ports}}" | findstr 8000
```

Stop the conflicting Docker Compose project/container before starting this application.

### API unhealthy / Qdrant name resolution

Check:

```powershell
docker compose logs api --tail=100
```

Test:

```powershell
docker compose exec api python -c "import socket; print(socket.gethostbyname('qdrant'))"
```

The API and Qdrant containers must share the same Docker network.

### `401 Unauthorized` / `Invalid API Key`

Check `.env`:

```env
GROQ_API_KEY=your_valid_key
```

Then recreate the API:

```powershell
docker compose up -d --force-recreate api
```

Verify without printing the key:

```powershell
docker compose exec api python -c "import os; print(bool(os.getenv('GROQ_API_KEY')))"
```

Expected:

```text
True
```

### PowerShell JSON error

Prefer `Invoke-RestMethod` with `ConvertTo-Json` rather than manually escaped JSON.

# Local Development

Start Qdrant:

```bash
docker compose up -d qdrant
```

Create environment:

```bash
python3.11 -m venv .venv
```

PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install:

```bash
pip install -r requirements.txt
```

Set:

```env
QDRANT_URL=http://localhost:6333
EMBEDDING_LOCAL_FILES_ONLY=false
EMBEDDING_CACHE_DIR=./model_cache
GROQ_API_KEY=your_groq_api_key
```

Run:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

# Quality Checks

```bash
ruff check app tests scripts ui
black --check --line-length 100 app tests scripts ui
mypy app --ignore-missing-imports
pytest -q
```

Tests mock embeddings/Groq and use an in-memory Qdrant client, so no model download, Qdrant daemon, or API key is required for the test suite. fileciteturn0file0L417-L437

# Stop / Reset

Stop containers:

```bash
docker compose down
```

Remove containers and named volumes:

```bash
docker compose down --volumes
```

⚠️ Removing volumes deletes persisted Qdrant/application data. fileciteturn0file0L117-L135

# Project Structure

```text
rag-app/
├── app/                  # FastAPI + RAG pipeline
├── data/                 # Documents / application data
├── deployment/           # AWS deployment files
├── docker/               # Docker assets
├── scripts/              # Ingestion scripts
├── tests/                # Tests
├── ui/                   # Streamlit UI
├── docker-compose.yml
├── requirements.txt
├── requirements-ui.txt
├── .env.example
└── README.md
```

# Deployment

The repository also contains documented AWS deployment paths for:

- EC2 + Docker Compose
- ECS Fargate + ALB + EFS
- GitHub OIDC deployment

See the `deployment/` directory and the full deployment documentation for production setup. fileciteturn0file0L441-L581

---

## Demo Flow

```mermaid
flowchart LR
    A[Upload PDF] --> B[Chunk]
    B --> C[Local BGE]
    C --> D[(Qdrant)]
    E[Ask Question] --> F[Embed Question]
    F --> G[Retrieve Context]
    D --> G
    G --> H[Prompt]
    H --> I[Groq]
    I --> J[Answer + Citations]
```
