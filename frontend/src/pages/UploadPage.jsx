import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";

function FileUploadTab({ token }) {
  const [file, setFile] = useState(null);
  const [allowedRoles, setAllowedRoles] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!file) return;
    setError(null);
    setResult(null);
    setSubmitting(true);
    try {
      const data = await api.upload(token, file, allowedRoles.trim() || undefined);
      setResult(data);
    } catch (err) {
      setError(err.detail || "Upload failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="field">
        <label htmlFor="file">File (.pdf, .csv, .json, .jsonl)</label>
        <input
          id="file"
          type="file"
          accept=".pdf,.csv,.json,.jsonl"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          required
        />
      </div>
      <div className="field">
        <label htmlFor="roles">Allowed roles (comma-separated, optional)</label>
        <input
          id="roles"
          value={allowedRoles}
          onChange={(e) => setAllowedRoles(e.target.value)}
          placeholder="defaults to your own role"
        />
      </div>
      {error && <div className="error-banner">{error}</div>}
      <button className="btn btn-primary" type="submit" disabled={submitting}>
        {submitting ? "Uploading..." : "Upload"}
      </button>
      {result && (
        <div className="card result-card">
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </form>
  );
}

function SqlIngestTab({ token }) {
  const [connectionString, setConnectionString] = useState("");
  const [tableName, setTableName] = useState("");
  const [allowedRoles, setAllowedRoles] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setResult(null);
    setSubmitting(true);
    try {
      const roles = allowedRoles
        .split(",")
        .map((r) => r.trim())
        .filter(Boolean);
      const data = await api.ingestSql(token, connectionString, tableName, roles, 2000);
      setResult(data);
    } catch (err) {
      setError(err.detail || "Ingestion failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="field">
        <label htmlFor="conn">Connection string</label>
        <input
          id="conn"
          value={connectionString}
          onChange={(e) => setConnectionString(e.target.value)}
          placeholder="postgresql://user:pass@host/db or sqlite:///C:/path/to.db"
          required
        />
      </div>
      <div className="field">
        <label htmlFor="table">Table name</label>
        <input id="table" value={tableName} onChange={(e) => setTableName(e.target.value)} required />
      </div>
      <div className="field">
        <label htmlFor="sql-roles">Allowed roles (comma-separated, optional)</label>
        <input
          id="sql-roles"
          value={allowedRoles}
          onChange={(e) => setAllowedRoles(e.target.value)}
          placeholder="defaults to your own role"
        />
      </div>
      {error && <div className="error-banner">{error}</div>}
      <button className="btn btn-primary" type="submit" disabled={submitting}>
        {submitting ? "Connecting..." : "Ingest table"}
      </button>
      {result && (
        <div className="card result-card">
          <pre>{JSON.stringify(result, null, 2)}</pre>
        </div>
      )}
    </form>
  );
}

export default function UploadPage() {
  const { token, user } = useAuth();
  const [tab, setTab] = useState("file");

  return (
    <div className="page">
      <h1>Ingest data</h1>
      <div className="tabs">
        <button className={`tab ${tab === "file" ? "active" : ""}`} onClick={() => setTab("file")} type="button">
          Upload file
        </button>
        {user?.role === "admin" && (
          <button className={`tab ${tab === "sql" ? "active" : ""}`} onClick={() => setTab("sql")} type="button">
            Connect SQL
          </button>
        )}
      </div>

      {tab === "file" && <FileUploadTab token={token} />}
      {tab === "sql" && user?.role === "admin" && <SqlIngestTab token={token} />}
    </div>
  );
}
