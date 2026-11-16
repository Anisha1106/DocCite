import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000/api/ask/stream";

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

type Source = {
  source: string;
  page: number;
  text: string;
  similarity: number;
};

type Message = {
  role: "user" | "assistant";
  text: string;
  sources: Source[];
  failed?: boolean;
};

type StreamEvent =
  | { type: "sources"; sources: Source[] }
  | { type: "token"; text: string }
  | { type: "done" };

type View = "home" | "chat";

export default function App() {
  const [view, setView] = useState<View>("home");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);

  function updateLast(change: (message: Message) => Message) {
    setMessages((prev) => [...prev.slice(0, -1), change(prev[prev.length - 1])]);
  }

  function handleEvent(event: StreamEvent) {
    if (event.type === "sources") {
      updateLast((m) => ({ ...m, sources: event.sources }));
    } else if (event.type === "token") {
      updateLast((m) => ({ ...m, text: m.text + event.text }));
    }
  }

  async function ask(question: string) {
    const asked = question.trim();
    if (!asked || loading) return;

    setLoading(true);
    setMessages((prev) => [
      ...prev,
      { role: "user", text: asked, sources: [] },
      { role: "assistant", text: "", sources: [] },
    ]);

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: asked }),
      });
      if (!response.ok || !response.body) {
        throw new Error(`Server returned ${response.status}`);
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
          if (line.trim()) handleEvent(JSON.parse(line) as StreamEvent);
        }
      }
    } catch {
      updateLast((m) => ({
        ...m,
        failed: true,
        text: "Could not reach the server. Start the backend with “uvicorn main:app --reload”, then ask again.",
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

function Landing({ onStart }: { onStart: () => void }) {
  return (
    <div className="landing">
      <header className="topbar">
        <span className="brand">
          <span className="brand-mark" aria-hidden="true" />
          RAG Chat
        </span>
        <a className="topbar-link" href={AUTHOR.github} target="_blank" rel="noreferrer">
          GitHub
        </a>
      </header>

      <section className="hero">
        <div className="hero-copy">
          <h1>Ask your documents. Get the answer and the page it came from.</h1>
          <p className="lede">
            RAG Chat searches your PDFs for the passages closest to your question, then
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
              PostgreSQL with pgvector compares that vector with every passage in your
              documents and returns the best matches.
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

type ChatProps = {
  messages: Message[];
  loading: boolean;
  onAsk: (question: string) => void;
  onHome: () => void;
  onClear: () => void;
};

function Chat({ messages, loading, onAsk, onHome, onClear }: ChatProps) {
  const [question, setQuestion] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    onAsk(question);
    setQuestion("");
  }

  return (
    <div className="chat">
      <header className="topbar">
        <button className="brand brand-button" onClick={onHome} title="Back to the start page">
          <span className="brand-mark" aria-hidden="true" />
          RAG Chat
        </button>
        {messages.length > 0 && (
          <button className="topbar-link" onClick={onClear} disabled={loading}>
            Clear chat
          </button>
        )}
      </header>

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

function sourceId(messageIndex: number, sourceNumber: number) {
  return `source-${messageIndex}-${sourceNumber}`;
}

function openSource(id: string) {
  const el = document.getElementById(id) as HTMLDetailsElement | null;
  if (!el) return;
  el.open = true;
  el.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

/** Turn citation markers like [1] into buttons that open the matching source. */
function renderAnswer(text: string, messageIndex: number, sourceCount: number): ReactNode[] {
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