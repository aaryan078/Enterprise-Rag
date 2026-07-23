import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";
import ConfidenceMeter from "../components/ConfidenceMeter";

export default function ChatPage() {
  const { token } = useAuth();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setError(null);
    setLoading(true);
    setResult(null);
    try {
      const data = await api.chat(token, query.trim());
      setResult(data);
    } catch (err) {
      setError(err.detail || "Query failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page">
      <h1>Ask a question</h1>

      <form className="chat-form" onSubmit={handleSubmit}>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. What is our VPN policy for remote employees?"
        />
        <button className="btn btn-primary" type="submit" disabled={loading}>
          {loading ? "Searching..." : "Ask"}
        </button>
      </form>

      {error && <div className="error-banner">{error}</div>}

      {result && (
        <>
          <div className="card answer-card">{result.answer}</div>

          <h2 style={{ fontSize: "1.05rem", marginBottom: 10 }}>
            Sources {result.citations.length === 0 && <span className="hint">(none found)</span>}
          </h2>

          <div className="citation-list">
            {result.citations.map((citation) => (
              <div className="card citation-card" key={citation.chunk_id}>
                <div className="citation-head">
                  <span className="citation-filename">
                    {citation.filename}
                    {citation.page_number != null ? ` · p.${citation.page_number}` : ""}
                  </span>
                  <ConfidenceMeter value={citation.confidence} />
                </div>
                {citation.heading && <div className="citation-meta">{citation.heading}</div>}
                <div className="citation-preview">{citation.text_preview}</div>
                <div className="badge-row">
                  {citation.retrieved_via.map((method) => (
                    <span className="badge" key={method}>
                      {method}
                    </span>
                  ))}
                  <span className="badge">{citation.extraction_method}</span>
                </div>
              </div>
            ))}
          </div>

          <details className="trace">
            <summary>Retrieval trace (raw scores, for debugging)</summary>
            <pre>{JSON.stringify(result.retrieval_trace, null, 2)}</pre>
          </details>
        </>
      )}
    </div>
  );
}
