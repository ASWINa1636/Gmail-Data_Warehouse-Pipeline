const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");

async function parseErrorDetail(resp) {
  try {
    const data = await resp.json();
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // ignore JSON parse failure
  }
  return null;
}

export async function getStats() {
  const resp = await fetch(`${API_URL}/stats`);
  if (!resp.ok) {
    throw new Error((await parseErrorDetail(resp)) || `HTTP ${resp.status}`);
  }
  return resp.json();
}

export async function ask({ query, top_k = 5, category, date_from, date_to, history }) {
  const body = { query, top_k };
  if (category && category !== "all") body.category = category;
  if (date_from) body.date_from = date_from;
  if (date_to) body.date_to = date_to;
  if (history && history.length > 0) body.history = history;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 70000);

  try {
    const resp = await fetch(`${API_URL}/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    if (!resp.ok) {
      const detail = await parseErrorDetail(resp);
      throw new Error(detail || "The model is not responding. Try again.");
    }
    return resp.json();
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error("The model is not responding. Try again.");
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}
