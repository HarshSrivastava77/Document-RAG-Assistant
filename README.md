# Offline-Vector RAG Application

Ask questions about your own documents and get answers with citations. Built with
**FastAPI, local BGE embeddings, Qdrant, Groq, Docker, and a browser UI**.

> **What "offline" means here:** parsing, embedding, and vector search run on your
> machine. Only the question and the retrieved passages are sent to Groq to write the
> answer, so that step needs internet access and a Groq API key.

Documents are chunked, embedded locally, stored in Qdrant, and retrieved at query time. Relevant context is sent to Groq to generate a grounded answer with citations.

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
- AWS EC2 and ECS deployment paths

## Prerequisites

- Docker Desktop / Docker Compose v2
- A valid Groq API key
- Python 3.11 only for local development

The configured Groq model is `openai/gpt-oss-120b`.

# Run with Docker

## 1. Clone and enter the project

```bash
git clone https://github.com/HarshSrivastava77/Offline-Vector-RAG-Application.git
cd Offline-Vector-RAG-Application
```

## 2. Create `.env`

```bash
cp .env.example .env           # macOS / Linux
Copy-Item .env.example .env    # Windows PowerShell
copy .env.example .env         # Windows Command Prompt
```

Set:

```env
GROQ_API_KEY=your_groq_api_key
QDRANT_URL=http://qdrant:6333
```

**Important:** inside Docker, use `qdrant:6333`, not `localhost:6333`.

The ports are published on your own computer only, because the app has no login. Set
`RAG_BIND_ADDRESS=0.0.0.0` in `.env` if other computers need to reach it.

## 3. Start the application

```powershell
docker compose up -d --build
```

The first build downloads the local BGE model into the API image.

## 4. Check containers

```powershell
docker compose ps
```

Expected:

```text
offline-vector-rag-application-api-1      Up (healthy)
offline-vector-rag-application-qdrant-1   Up (healthy)
offline-vector-rag-application-ui-1       Up (healthy)
```

## 5. Test the API

```powershell
curl.exe http://localhost:8000/health
```

Expected:

```json
{"status":"ok","qdrant":"ok","embedding_model":"BAAI/bge-small-en-v1.5"}
```

The health endpoint returns HTTP 200 when Qdrant is reachable.

## 6. Open the application

Browser UI:

**http://localhost:8000**

FastAPI docs:

**http://localhost:8000/docs**

Qdrant dashboard:

**http://localhost:6333/dashboard**

Optional Streamlit UI:

**http://localhost:8501**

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

The query response contains `answer` and `citations`.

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

Put files in `data/`, which is mounted read-only in the API container as `imports`:

```bash
curl -X POST http://localhost:8000/ingest -F "folder_path=imports"
```

For local development without Docker:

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

The next ingestion/query recreates the collection.

# Configuration

Common settings:

| Variable | Default |
|---|---|
| `GROQ_API_KEY` | unset |
| `QDRANT_URL` | `http://qdrant:6333` |
| `QDRANT_API_KEY` | unset (needed for Qdrant Cloud) |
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
| `RAG_BIND_ADDRESS` | `127.0.0.1` |
| `MAX_UPLOAD_BYTES` | `26214400` (25 MB) |

See `.env.example` for the complete configuration list.

# Troubleshooting

### `no configuration file provided`

You are in the wrong directory. Run the command from the folder that contains
`docker-compose.yml`:

```powershell
cd Offline-Vector-RAG-Application
```

### `port is already allocated`

Check who owns port 8000:

```powershell
docker ps --format "table {{.Names}}\t{{.Ports}}" | findstr 8000
```

Stop that container, or keep it running and give this app other ports in `.env`:

```env
RAG_API_PORT=8001
RAG_UI_PORT=8502
RAG_QDRANT_HTTP_PORT=6343
RAG_QDRANT_GRPC_PORT=6344
```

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
black --check app tests scripts ui
mypy app --ignore-missing-imports
pytest -q
```

Tests mock embeddings/Groq and use an in-memory Qdrant client, so no model download, Qdrant daemon, or API key is required for the test suite.

# Stop / Reset

Stop containers:

```bash
docker compose down
```

Remove containers and named volumes:

```bash
docker compose down --volumes
```

⚠️ Removing volumes deletes persisted Qdrant/application data.

# Project Structure

```text
Offline-Vector-RAG-Application/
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

The templates are in `deployment/`, and the ECS workflow in
`.github/workflows/deploy.yml` runs only when started manually from the Actions tab.
Both create billable AWS resources, so set a budget alert first. The app has no login:
put authentication in front of it before exposing it to the internet.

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


## Author

**Harsh Srivastava** — [@HarshSrivastava77](https://github.com/HarshSrivastava77)
