import { useEffect, useState } from "react";
import { ask, getStats } from "./api.js";
import ChatWindow from "./components/ChatWindow.jsx";
import Filters from "./components/Filters.jsx";
import InputBar from "./components/InputBar.jsx";

const INITIAL_MESSAGE = {
  id: 1,
  role: "assistant",
  text: "Hi! Ask me about your emails.",
  sources: [],
};

export default function App() {
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState("all");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [loading, setLoading] = useState(false);
  const [backendDown, setBackendDown] = useState(false);

  useEffect(() => {
    let active = true;
    getStats()
      .then((data) => {
        if (!active) return;
        setCategories(data.categories || []);
        setBackendDown(false);
      })
      .catch(() => {
        if (!active) return;
        setBackendDown(true);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSend(query) {
    const userMsgId = Date.now();
    const pendingId = userMsgId + 1;

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", text: query, sources: [] },
      { id: pendingId, role: "assistant", text: "Thinking...", sources: [], pending: true },
    ]);
    setLoading(true);

    const history = messages
      .filter((m) => !m.pending && !m.isError && m.id !== 1)
      .slice(-6)
      .map((m) => ({ role: m.role, text: m.text.slice(0, 1000) }));

    try {
      const data = await ask({
        query,
        top_k: 5,
        category,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
        history,
      });

      setBackendDown(false);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId
            ? {
                ...m,
                text: data.answer || "I could not find this in your emails.",
                sources: data.sources || [],
                pending: false,
              }
            : m
        )
      );
    } catch (err) {
      const msg =
        err?.message && !err.message.startsWith("Failed to fetch")
          ? err.message
          : "The model is not responding. Try again.";

      setMessages((prev) =>
        prev.map((m) =>
          m.id === pendingId
            ? { ...m, text: msg, sources: [], pending: false, isError: true }
            : m
        )
      );
    } finally {
      setLoading(false);
    }
  }

  function handleClear() {
    setMessages([{ ...INITIAL_MESSAGE, id: Date.now() }]);
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header__top">
          <h1>Ask My Inbox</h1>
          <button
            type="button"
            className="clear-btn"
            onClick={handleClear}
            disabled={loading}
          >
            Clear chat
          </button>
        </div>

        <Filters
          categories={categories}
          category={category}
          onCategoryChange={setCategory}
          dateFrom={dateFrom}
          onDateFromChange={setDateFrom}
          dateTo={dateTo}
          onDateToChange={setDateTo}
          disabled={loading}
        />
      </header>

      {backendDown && (
        <div className="status-banner" role="alert">
          Backend not reachable. Is the API running?
        </div>
      )}

      <ChatWindow messages={messages} />
      <InputBar onSend={handleSend} disabled={loading} />
    </div>
  );
}
