# DocCite

DocCite answers questions about PDF documents and cites the pages that support each answer. It is a small Retrieval-Augmented Generation (RAG) app built with React, FastAPI, PostgreSQL, and open-source Hugging Face models.

## Features

- Upload, list, and delete PDF documents in the browser.
- Extract page text, split it into overlapping chunks, and store normalized embeddings in PostgreSQL with pgvector.
- Retrieve passages with vector search and PostgreSQL full-text search.
- Stream answers as newline-delimited JSON (NDJSON), with source passages sent before answer tokens.
- Show clickable citations that open the cited passage and page.
- Skip generation when there are no documents or the best matches are below the configured similarity threshold.

## Architecture

```mermaid
flowchart LR
    UI[React and Vite UI]
    API[FastAPI]
    PDF[PDF text extraction]
    CHUNK[Word chunking]
    EMBED[Sentence Transformer]
    DB[(PostgreSQL and pgvector)]
    FTS[PostgreSQL full-text search]
    LLM[Hugging Face Qwen 0.5B]

    UI -->|Upload PDF| API --> PDF --> CHUNK --> EMBED --> DB
    UI -->|Question| API --> EMBED
    EMBED --> DB
    DB -->|Vector candidates| API
    FTS -->|Keyword candidates| API
    DB --- FTS
    API --> LLM -->|NDJSON sources, tokens, done or error| UI
```

PDF ingestion follows the small pipeline files in `backend/`: `load.py` extracts text with page numbers, `chunk.py` splits each page, `embed.py` creates vectors, and `store.py` saves the text and vectors. `retrieve.py` combines vector and full-text results. `ask.py` builds the prompt and streams generated text. `main.py` exposes the pipeline through FastAPI.

## Stack

| Part | Technology |
| --- | --- |
| Web interface | React, plain JavaScript/JSX, Vite |
| API | Python, FastAPI, Uvicorn |
| PDF text | pypdf |
| Embeddings | `sentence-transformers`, `BAAI/bge-small-en-v1.5` (384 dimensions) |
| Answer generation | Hugging Face Transformers, `Qwen/Qwen2.5-0.5B-Instruct` |
| Database and vector search | PostgreSQL 17, pgvector |
| Keyword search | PostgreSQL English full-text search |
| Runtime | Docker Compose |

## Run with Docker

You need Docker Desktop with Compose. From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

Open [http://localhost:5173](http://localhost:5173). The API is available at [http://localhost:8000](http://localhost:8000), with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs). Upload a PDF in the Documents panel to index it.

Compose starts PostgreSQL, the API, and the frontend. It waits for health checks before starting dependent services. PostgreSQL data, uploaded PDFs, and the Hugging Face model cache use named volumes. The backend image installs the CPU-only PyTorch wheel. The first document upload and first question download the embedding and language models into the cache; allow time and disk space for that initial setup.

To stop the services, press `Ctrl+C`. To stop and remove the containers while keeping named volumes, run `docker compose down`.

## Run locally for development

Requirements: Python 3.12, Node.js 20.19 or newer (or 22.12 or newer), and Docker Compose for PostgreSQL.

Start the database and prepare Python:

```bash
docker compose up -d db
cp .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

Start the API in one terminal:

```bash
cd backend
uvicorn main:app --reload
```

In another terminal, start the frontend:

```bash
cd frontend
npm ci
VITE_API_URL=http://127.0.0.1:8000 npm run dev
```

Open [http://localhost:5173](http://localhost:5173). The root `.env` file controls backend settings. For the frontend, set `VITE_API_URL` in its shell or in `frontend/.env.local`. The default local database URL points at the Compose database on port 5435.

## Configuration

Copy `.env.example` to `.env` and change settings as needed.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | local PostgreSQL on port 5435 | PostgreSQL connection string |
| `EMBED_MODEL` | `BAAI/bge-small-en-v1.5` | Sentence Transformer model |
| `LLM_MODEL` | `Qwen/Qwen2.5-0.5B-Instruct` | Text generation model |
| `CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed browser origins |
| `TOP_K` | `3` | Number of passages to retrieve |
| `MIN_SIMILARITY` | `0.35` | Minimum vector similarity before generation |
| `CHUNK_SIZE` | `250` | Words per chunk |
| `CHUNK_OVERLAP` | `40` | Repeated words between adjacent chunks |
| `MAX_QUESTION_LENGTH` | `1000` | Maximum question length in characters |
| `MAX_NEW_TOKENS` | `300` | Maximum generated answer length |
| `MAX_UPLOAD_MB` | `10` | Maximum PDF size |
| `VITE_API_URL` | `http://127.0.0.1:8000` | API base URL for local frontend development |
| `VITE_MAX_UPLOAD_MB` | `10` | Upload limit displayed by the frontend; keep it aligned with `MAX_UPLOAD_MB` |

The frontend Docker image leaves `VITE_API_URL` empty and routes `/api` through Nginx to the backend container.

## API and stream format

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Health check |
| `GET` | `/api/documents` | List indexed PDFs |
| `POST` | `/api/documents` | Upload and index one PDF (`multipart/form-data`, field `file`) |
| `DELETE` | `/api/documents/{source}` | Delete one indexed PDF |
| `POST` | `/api/ask` | Return a complete answer and sources |
| `POST` | `/api/ask/stream` | Stream sources and answer as NDJSON |

An NDJSON response has one JSON object per line. The stream sends sources first, followed by answer tokens and then a terminal event:

```json
{"type":"sources","sources":[{"source":"guide.pdf","page":2,"text":"...","similarity":0.82}]}
{"type":"token","text":"The policy allows..."}
{"type":"done"}
```

If retrieval, model loading, or generation fails, the stream sends an `error` event with a readable message.

## Design decisions

- **Small visible pipeline.** Each RAG step has its own short Python module, so it is possible to follow the data from a PDF page through retrieval and generation.
- **PostgreSQL for text and vectors.** One database stores source text, page numbers, embeddings, and the full-text search index.
- **Hybrid ranking with Reciprocal Rank Fusion (RRF).** The query retrieves vector matches and keyword matches, then combines their ranks with `1 / (60 + rank)`. The app returns the original vector similarity for thresholding and display.
- **Citations come from retrieved passages.** The model writes citation markers, while the source list and page numbers are assembled by the backend from database results.
- **Streaming uses NDJSON.** Separate `sources`, `token`, `done`, and `error` events are easy to parse with the browser Fetch API.
- **No RAG framework or frontend framework.** The retrieval and generation steps stay explicit, and the UI uses React without a state library or component framework.

## Retrieval evaluation

The evaluation uses an original, self-authored 12-page employee handbook in `backend/eval/sample_handbook.pdf` and 20 questions with expected page numbers in `backend/eval/questions.json`. It compares vector-only search with hybrid search at `k=3`:

| Retrieval method | Hit Rate@3 | MRR@3 |
| --- | ---: | ---: |
| Vector only | 1.000 (20/20) | 0.975 |
| Hybrid (vector + full-text) | 1.000 (20/20) | 1.000 |

On this set, hybrid search kept Hit Rate@3 level and improved MRR by 0.025. The sample is small and synthetic, so these scores are a reproducible example, not a claim about performance on arbitrary PDFs.

Run the evaluation with the Docker database available:

```bash
docker compose exec backend python eval/evaluate.py
```

The script temporarily indexes the sample under a dedicated source name, prints both scores, and removes that evaluation document afterward.

## Tests

Install the development dependency and run the backend tests:

```bash
pip install -r backend/requirements-dev.txt
python -m pytest backend/tests
```

The tests cover chunking, retrieval query behavior, API validation, mocked answer generation, streaming errors, and document management.

## Limitations

- Scanned PDFs without an embedded text layer need OCR; this app does not perform OCR.
- Fixed word-count chunks can split sentences and concepts.
- Retrieval quality depends on the PDF text, query wording, model, and similarity threshold. The bundled evaluation has only 20 synthetic questions.
- The language model may produce unsupported details despite the context-only prompt. Check the cited passage for important answers.
- Local CPU generation is slow, and the first run downloads model files.
- The default embedding model is intended for English text.
- Answers use only the top few passages, so broad requests such as “summarize the whole document” may miss information.
- The API currently has no authentication; use it on a trusted local network.
