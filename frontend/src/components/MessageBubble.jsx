import { useState } from "react";
import SourceCard from "./SourceCard.jsx";

const CITATION_RE = /(\[\d+\])/g;

function renderTextWithCitations(text, sources, onCitationClick) {
  if (!sources || sources.length === 0) {
    return text;
  }
  const availableNumbers = new Set(sources.map((s) => s.n));
  const parts = String(text || "").split(CITATION_RE);

  return parts.map((part, idx) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      const n = Number(match[1]);
      if (availableNumbers.has(n)) {
        return (
          <button
            key={idx}
            type="button"
            className="citation-link"
            onClick={() => onCitationClick(n)}
            aria-label={`Jump to source ${n}`}
          >
            {part}
          </button>
        );
      }
    }
    return part;
  });
}

export default function MessageBubble({ message }) {
  const [highlightedSource, setHighlightedSource] = useState(null);
  const isUser = message.role === "user";
  const sources = message.sources || [];

  function handleCitationClick(n) {
    setHighlightedSource(n);
    const el = document.getElementById(`msg-${message.id}-src-${n}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
    setTimeout(() => {
      setHighlightedSource((prev) => (prev === n ? null : prev));
    }, 2000);
  }

  return (
    <div className={`message-row ${isUser ? "message-row--user" : "message-row--assistant"}`}>
      <div
        className={`bubble ${isUser ? "bubble--user" : "bubble--assistant"} ${
          message.isError ? "bubble--error" : ""
        }`}
      >
        <div className="bubble__text">
          {isUser
            ? message.text
            : renderTextWithCitations(message.text, sources, handleCitationClick)}
        </div>

        {!isUser && sources.length > 0 && (
          <div className="sources-list">
            <div className="sources-list__label">Sources</div>
            {sources.map((src) => (
              <SourceCard
                key={src.n}
                source={src}
                elementId={`msg-${message.id}-src-${src.n}`}
                highlighted={highlightedSource === src.n}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
