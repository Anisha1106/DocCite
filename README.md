# RAG Chat

A chat application that answers questions about your own PDF documents and shows the page each answer came from. It has a React interface, a FastAPI backend and a Retrieval-Augmented Generation (RAG) pipeline written without LangChain or LlamaIndex.

This is the second project in my RAG series. It turns the command-line pipeline from [rag-from-scratch](https://github.com/gecher/rag-from-scratch) into a full web application.

![RAG Chat landing page](docs/screenshot.png)

## Features

- **Answers with sources.** Every answer lists the file and page of the passages it was written from.
- **Clickable citations.** Citation numbers in the answer open the matching passage.
- **Streaming.** The answer appears word by word as the model writes it, and the sources appear first.
- **Runs locally.** The embedding model, the language model and the database all run on your machine, so your documents stay on your computer.
- **Honest refusals.** The model is instructed to answer only from the retrieved passages and to say so when the answer is not there.

## How it works

```
                 React UI  (frontend, port 5173)
                     |
                     |  POST /api/ask/stream
                     v
                 FastAPI   (backend, port 8000)
                     |
        +------------+-------------+
        |                          |
   1. embed the question      3. language model writes the
   2. find the closest           answer from those passages,
      passages in pgvector       streamed back to the UI
```

Documents are prepared once, before any question is asked:

```
PDFs -> load -> chunk -> embed -> store in PostgreSQL (pgvector)
```

The API streams one JSON object per line: the sources first, then the answer in pieces.

```
{"type": "sources", "sources": [...]}
{"type": "token", "text": "The"}
{"type": "token", "text": " answer"}
{"type": "done"}
```

## Tech stack

| Layer | Technology |
|-------|------------|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI, Uvicorn |
| Vector storage | PostgreSQL 17 with pgvector |
| Embeddings | sentence-transformers, `BAAI/bge-small-en-v1.5` |
| Language model | Hugging Face transformers, `Qwen/Qwen2.5-1.5B-Instruct` |
| Infrastructure | Docker |

## Project structure

```
rag-chat/
├── backend/
│   ├── load.py          # extract text from PDFs
│   ├── chunk.py         # split pages into overlapping chunks
│   ├── embed.py         # turn text into vectors
│   ├── store.py         # save chunks and vectors in pgvector
│   ├── retrieve.py      # find the closest chunks for a question
│   ├── ask.py           # build the prompt and generate the answer
│   ├── main.py          # FastAPI endpoints
│   └── requirements.txt
├── frontend/            # React app
├── data/                # put your PDFs here
├── docker-compose.yml
└── .env.example
```

## Getting started

### Requirements

- Python 3.10 or newer
- Node.js 20 or newer
- Docker Desktop
- About 5 GB of free disk space for the models

### 1. Clone and set up the backend

```bash
git clone https://github.com/gecher/rag-chat.git
cd rag-chat

python -m venv .venv
```

Activate the environment:

```bash
# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install the packages, start the database and create your settings file:

```bash
pip install -r backend/requirements.txt
docker compose up -d
```

```bash
# Windows (PowerShell)
Copy-Item .env.example .env

# macOS / Linux
cp .env.example .env
```

### 2. Add your documents

Put one or more PDF files in the `data` folder, then load them into the database:

```bash
cd backend
python store.py
```

Run this again whenever you add, rename or change a document.

### 3. Start the backend

From the `backend` folder:

```bash
uvicorn main:app --reload
```

The API is now at `http://127.0.0.1:8000`. The first question loads the language model, so it takes longer.

### 4. Start the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Returns `{"status": "ok"}` |
| POST | `/api/ask` | Returns the complete answer and its sources |
| POST | `/api/ask/stream` | Streams the sources, then the answer, as one JSON object per line |

Request body for both `ask` endpoints:

```json
{ "question": "What does the document say about evaluation?" }
```

## Design decisions

- **No RAG framework.** Each pipeline step is a small function, so nothing is hidden and each part can be replaced on its own.
- **PostgreSQL with pgvector, not a separate vector database.** One database holds both the text and the vectors, which is simpler to run and fits systems that already use PostgreSQL.
- **Sources are sent before the answer.** Retrieval finishes long before generation, so the interface can show the passages while the model is still writing.
- **Newline-delimited JSON for streaming.** It is easy to produce in FastAPI and easy to parse in the browser with `fetch`, and it carries different event types in one stream.
- **The source list comes from the code, not from the model.** It is always accurate, even when the model cites badly.

## Limitations

- **Slow answers on a CPU.** A local language model can take a minute or more to start writing. A GPU or a hosted model would make this much faster.
- **Whole-document questions work poorly.** The app answers from the few passages closest to the question, so "summarise this document" only summarises those passages.
- **Vector search only.** The best passage is sometimes found but not ranked first, and exact terms such as names and codes are matched less reliably than with keyword search.
- **Fixed-size chunking** cuts through sentences and paragraphs.
- **English only.** The embedding model is trained on English text.
- **No conversation memory.** Each question is answered on its own, without the earlier messages.

## Roadmap

- Hybrid search that combines keyword and vector results
- A reranker to put the most relevant passage first
- An evaluation set to measure answer quality after each change

## Author

Designed and built by Getacher Ashebir ([@gecher](https://github.com/gecher)), Addis Ababa, Ethiopia.
