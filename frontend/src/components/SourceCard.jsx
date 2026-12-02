import { useEffect, useState } from "react";

function formatShortDate(iso) {
  if (!iso) return "Unknown date";
  return iso.slice(0, 10);
}

export default function SourceCard({ source, elementId, highlighted }) {
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (highlighted) {
      setExpanded(true);
    }
  }, [highlighted]);

  return (
    <div
      id={elementId}
      className={`source-card ${highlighted ? "source-card--highlighted" : ""}`}
    >
      <button
        type="button"
        className="source-card__toggle"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <span className="source-card__title">
          [{source.n}] {source.subject || "(no subject)"}
        </span>
        <span className="source-card__meta">
          {source.sender || "Unknown"} · {formatShortDate(source.sent_at)}
        </span>
      </button>

      {expanded && (
        <div className="source-card__snippet">
          {source.snippet || "(No preview text)"}
        </div>
      )}
    </div>
  );
}
