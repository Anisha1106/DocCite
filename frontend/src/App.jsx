import { useEffect, useRef, useState } from "react";
import "./App.css";

const API_BASE = (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const ASK_URL = `${API_BASE}/api/ask/stream`;
const DOCUMENTS_URL = `${API_BASE}/api/documents`;
const MAX_UPLOAD_MB = Number(import.meta.env.VITE_MAX_UPLOAD_MB || 10);

const AUTHOR = {
  name: "Getacher Ashebir",
  github: "https://github.com/gecher",
  place: "Addis Ababa, Ethiopia",
};

const STARTER_QUESTIONS = [
  "Summarise the main points of the document",
  "What are the key requirements?",
  "Which terms are defined, and what do they mean?",
];

async function readErrorDetail(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail) && data.detail[0]?.msg) return data.detail[0].msg;
  } catch {
    // Ignore non-JSON error responses
  }
  return "";
}

export default function App() {
  const [view, setView] = useState("home");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  function updateLast(change) {
    setMessages((prev) => [...prev.slice(0, -1), change(prev[prev.length - 1])]);
  }

  function handleEvent(event) {
    if (event.type === "sources") {
      updateLast((m) => ({ ...m, sources: event.sources }));
    } else if (event.type === "token") {
      updateLast((m) => ({ ...m, text: m.text + event.text }));
    } else if (event.type === "error") {
      updateLast((m) => ({
        ...m,
        failed: true,
        text: event.message || "The server encountered an error while answering.",
      }));
    }
  }

  async function ask(question) {
    const asked = question.trim();
    if (!asked || loading) return;

    setLoading(true);
    setMessages((prev) => [
      ...prev,
      { role: "user", text: asked, sources: [] },
      { role: "assistant", text: "", sources: [] },
    ]);

    try {
      let response;
      try {
        response = await fetch(ASK_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: asked }),
        });
      } catch {
        updateLast((m) => ({
          ...m,
          failed: true,
          text: "Could not reach the server. Start the backend, then ask again.",
        }));
        return;
      }

      if (!response.ok || !response.body) {
        const detail = await readErrorDetail(response);
        updateLast((m) => ({
          ...m,
          failed: true,
          text: detail
            ? `Server error (${response.status}): ${detail}`
            : `The server returned an error (${response.status}). Please try again.`,
        }));
        return;
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";

        for (const line of lines) {
          if (line.trim()) handleEvent(JSON.parse(line));
        }
      }

      if (buffer.trim()) {
        handleEvent(JSON.parse(buffer));
      }
    } catch {
      updateLast((m) => ({
        ...m,
        failed: true,
        text: "The server returned an unreadable response. Please try again.",
      }));
    } finally {
      setLoading(false);
    }
  }

  if (view === "home") {
    return <Landing onStart={() => setView("chat")} />;
  }

  return (
    <Chat
      messages={messages}
      loading={loading}
      onAsk={ask}
      onHome={() => setView("home")}
      onClear={() => setMessages([])}
    />
  );
}

/* ---------- Landing page ---------- */

function Landing({ onStart }) {
  return (
    <div className="landing">
      <header className="topbar">
        <span className="brand">
          <span className="brand-mark" aria-hidden="true" />
          DocCite
        </span>
        <a className="topbar-link" href={AUTHOR.github} target="_blank" rel="noreferrer">
          GitHub
        </a>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <h1>Ask your documents. Get the answer and the page it came from.</h1>
          <p className="lede">
            DocCite searches your PDFs for the passages closest to your question, then
            writes an answer using only those passages. Every claim links back to its page.
          </p>
          <div className="hero-actions">
            <button className="primary" onClick={onStart}>
              Ask a question
            </button>
            <a className="secondary" href="#how-it-works">
              See how it works
            </a>
          </div>
        </div>

        <figure className="demo">
          <div className="sheet">
            <p className="sheet-title">Employee handbook, page 12</p>
            <p className="sheet-text">
              Leave is counted in working days and must be agreed with your manager in
              advance.{" "}
              <mark>
                New employees receive 16 working days of annual leave in their first year.
              </mark>
              <sup className="note">1</sup> One additional day is added for each further
              year of service.
            </p>
          </div>

          <div className="demo-chat">
            <p className="demo-question">How much annual leave do new employees get?</p>
            <p className="demo-answer">
              New employees get 16 working days of annual leave in their first year
              <span className="cite">1</span>
            </p>
          </div>
          <figcaption>An example of an answer and the passage behind it</figcaption>
        </figure>
      </section>

      <section className="how" id="how-it-works">
        <h2>How it works</h2>
        <ol className="steps">
          <li>
            <h3>You ask in plain language</h3>
            <p>
              Your question is turned into a vector, a list of numbers that captures what
              it means.
            </p>
          </li>
          <li>
            <h3>It finds the closest passages</h3>
            <p>
              PostgreSQL combines vector similarity with keyword search, then returns the
              passages that rank highest.
            </p>
          </li>
          <li>
            <h3>It answers from those passages only</h3>
            <p>
              A language model writes the answer from what was found and cites each
              passage. If the answer is not there, it says so.
            </p>
          </li>
        </ol>
      </section>

      <section className="built">
        <p>
          Built with React, FastAPI, PostgreSQL with pgvector and open-source models that
          run on your own machine. Your documents stay on your computer.
        </p>
        <button className="primary" onClick={onStart}>
          Ask a question
        </button>
      </section>

      <Footer />
    </div>
  );
}

function Footer() {
  return (
    <footer className="footer">
      <p>
        Designed and built by{" "}
        <a href={AUTHOR.github} target="_blank" rel="noreferrer">
          {AUTHOR.name}
        </a>
      </p>
      <p>{AUTHOR.place}</p>
    </footer>
  );
}

/* ---------- Chat ---------- */

function Chat({ messages, loading, onAsk, onHome, onClear }) {
  const [question, setQuestion] = useState("");
  const [documents, setDocuments] = useState([]);
  const [docsOpen, setDocsOpen] = useState(false);
  const [docsLoading, setDocsLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [deletingSource, setDeletingSource] = useState(null);
  const [docStatus, setDocStatus] = useState(null);
  const bottomRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    let active = true;

    async function loadDocuments() {
      setDocsLoading(true);
      try {
        const response = await fetch(DOCUMENTS_URL);
        if (!response.ok) {
          const detail = await readErrorDetail(response);
          throw new Error(detail || `Server error (${response.status})`);
        }
        const data = await response.json();
        if (!active) return;
        const list = data.documents || [];
        setDocuments(list);
        if (list.length === 0) {
          setDocsOpen(true);
        }
      } catch (err) {
        if (!active) return;
        const isNetworkError = err instanceof TypeError;
        setDocStatus({
          type: "error",
          text: isNetworkError
            ? "Could not reach the server to load documents."
            : err.message,
        });
      } finally {
        if (active) setDocsLoading(false);
      }
    }

    loadDocuments();
    return () => {
      active = false;
    };
  }, []);

  async function refreshDocuments() {
    const response = await fetch(DOCUMENTS_URL);
    if (!response.ok) {
      const detail = await readErrorDetail(response);
      throw new Error(detail || `Server error (${response.status})`);
    }
    const data = await response.json();
    setDocuments(data.documents || []);
  }

  async function handleFileSelect(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file || uploading) return;

    const isPdfName = file.name.toLowerCase().endsWith(".pdf");
    const isPdfType = !file.type || file.type === "application/pdf" || file.type === "application/x-pdf";
    if (!isPdfName || !isPdfType) {
      setDocStatus({ type: "error", text: "Please select a valid PDF file (.pdf)." });
      return;
    }
    if (file.size === 0) {
      setDocStatus({ type: "error", text: "The selected PDF file is empty." });
      return;
    }
    if (file.size > MAX_UPLOAD_MB * 1024 * 1024) {
      setDocStatus({
        type: "error",
        text: `File exceeds the ${MAX_UPLOAD_MB} MB limit.`,
      });
      return;
    }

    setUploading(true);
    setDocStatus({ type: "loading", text: `Uploading and indexing ${file.name}...` });

    const formData = new FormData();
    formData.append("file", file);

    try {
      let response;
      try {
        response = await fetch(DOCUMENTS_URL, { method: "POST", body: formData });
      } catch {
        setDocStatus({
          type: "error",
          text: "Could not reach the server. Start the backend, then upload again.",
        });
        return;
      }

      if (!response.ok) {
        const detail = await readErrorDetail(response);
        setDocStatus({
          type: "error",
          text: detail
            ? `Upload failed (${response.status}): ${detail}`
            : `Upload failed with server error (${response.status}).`,
        });
        return;
      }

      const uploaded = await response.json();
      await refreshDocuments();
      setDocStatus({
        type: "success",
        text: `Indexed ${uploaded.source} (${uploaded.pages} pages, ${uploaded.chunks} chunks).`,
      });
    } catch {
      setDocStatus({
        type: "error",
        text: "Upload succeeded, but the document list could not be refreshed.",
      });
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(source) {
    if (deletingSource || uploading) return;

    setDeletingSource(source);
    setDocStatus({ type: "loading", text: `Deleting ${source}...` });

    try {
      let response;
      try {
        response = await fetch(`${DOCUMENTS_URL}/${encodeURIComponent(source)}`, {
          method: "DELETE",
        });
      } catch {
        setDocStatus({
          type: "error",
          text: "Could not reach the server while deleting the document.",
        });
        return;
      }

      if (!response.ok) {
        const detail = await readErrorDetail(response);
        setDocStatus({
          type: "error",
          text: detail
            ? `Delete failed (${response.status}): ${detail}`
            : `Delete failed with server error (${response.status}).`,
        });
        return;
      }

      setDocuments((prev) => prev.filter((doc) => doc.source !== source));
      setDocStatus({ type: "success", text: `Deleted ${source}.` });
    } finally {
      setDeletingSource(null);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    onAsk(question);
    setQuestion("");
  }

  return (
    <div className="chat">
      <header className="topbar">
        <button className="brand brand-button" onClick={onHome} title="Back to the start page">
          <span className="brand-mark" aria-hidden="true" />
          DocCite
        </button>
        <div className="topbar-actions">
          <button
            className="topbar-link"
            onClick={() => setDocsOpen((open) => !open)}
            aria-expanded={docsOpen}
          >
            Documents ({documents.length})
          </button>
          {messages.length > 0 && (
            <button className="topbar-link" onClick={onClear} disabled={loading}>
              Clear chat
            </button>
          )}
        </div>
      </header>

      {docsOpen && (
        <section className="docs-panel" aria-label="Documents">
          <div className="docs-header">
            <div>
              <h2 className="docs-title">Your PDFs</h2>
              <p className="docs-hint">Upload PDF files up to {MAX_UPLOAD_MB} MB.</p>
            </div>
            <div>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,application/pdf"
                onChange={handleFileSelect}
                hidden
              />
              <button
                type="button"
                className="docs-upload"
                onClick={() => fileInputRef.current?.click()}
                disabled={uploading || Boolean(deletingSource)}
              >
                {uploading ? "Uploading..." : "Upload PDF"}
              </button>
            </div>
          </div>

          {docStatus && (
            <p className={`docs-status ${docStatus.type}`} role="status">
              {docStatus.text}
            </p>
          )}

          {docsLoading ? (
            <p className="docs-empty">Loading documents...</p>
          ) : documents.length === 0 ? (
            <p className="docs-empty">No PDFs indexed yet. Upload a PDF to start asking questions.</p>
          ) : (
            <ul className="docs-list">
              {documents.map((doc) => (
                <li key={doc.source} className="docs-item">
                  <span className="docs-name">{doc.source}</span>
                  <span className="docs-meta">
                    {doc.pages} {doc.pages === 1 ? "page" : "pages"} · {doc.chunks}{" "}
                    {doc.chunks === 1 ? "chunk" : "chunks"}
                  </span>
                  <button
                    type="button"
                    className="docs-delete"
                    onClick={() => handleDelete(doc.source)}
                    disabled={uploading || Boolean(deletingSource)}
                  >
                    {deletingSource === doc.source ? "Deleting..." : "Delete"}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <main className="thread">
        {messages.length === 0 && (
          <div className="empty">
            <h2>What do you want to know?</h2>
            <p>Ask about anything in your documents, or start with one of these.</p>
            <div className="starters">
              {STARTER_QUESTIONS.map((q) => (
                <button key={q} onClick={() => onAsk(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((message, index) =>
          message.role === "user" ? (
            <p key={index} className="question">
              {message.text}
            </p>
          ) : (
            <article key={index} className={`answer${message.failed ? " failed" : ""}`}>
              {message.text ? (
                <p className="answer-text">
                  {renderAnswer(message.text, index, message.sources.length)}
                </p>
              ) : (
                <p className="reading">Reading the closest passages</p>
              )}

              {message.sources.length > 0 && (
                <div className="sources">
                  <p className="sources-title">Sources</p>
                  {message.sources.map((s, i) => (
                    <details key={i} id={sourceId(index, i + 1)}>
                      <summary>
                        <span className="cite">{i + 1}</span>
                        <span className="source-name">{s.source}</span>
                        <span className="source-page">page {s.page}</span>
                      </summary>
                      <p>{s.text}</p>
                    </details>
                  ))}
                </div>
              )}
            </article>
          ),
        )}
        <div ref={bottomRef} />
      </main>

      <form className="composer" onSubmit={handleSubmit}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about your documents"
          aria-label="Your question"
          disabled={loading}
          autoFocus
        />
        <button className="primary" type="submit" disabled={loading || !question.trim()}>
          {loading ? "Answering" : "Ask"}
        </button>
      </form>

      <p className="credit">
        Built by{" "}
        <a href={AUTHOR.github} target="_blank" rel="noreferrer">
          {AUTHOR.name}
        </a>
      </p>
    </div>
  );
}

function sourceId(messageIndex, sourceNumber) {
  return `source-${messageIndex}-${sourceNumber}`;
}

function openSource(id) {
  const el = document.getElementById(id);
  if (!el) return;
  el.open = true;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/** Turn citation markers like [1] into buttons that open the matching source. */
function renderAnswer(text, messageIndex, sourceCount) {
  return text.replace(/\s+(\[\d+\])/g, "$1").split(/(\[\d+\])/g).map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    const number = match ? Number(match[1]) : 0;
    if (number >= 1 && number <= sourceCount) {
      return (
        <button
          key={i}
          className="cite"
          onClick={() => openSource(sourceId(messageIndex, number))}
          title={`Open source ${number}`}
        >
          {number}
        </button>
      );
    }
    return <span key={i}>{part}</span>;
  });
}
