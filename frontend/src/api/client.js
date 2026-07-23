const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8123";

class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === "string" ? detail : JSON.stringify(detail));
    this.status = status;
    this.detail = detail;
  }
}

async function request(path, { method = "GET", token, body, isForm = false } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !isForm) headers["Content-Type"] = "application/json";

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : await response.text();

  if (!response.ok) {
    throw new ApiError(response.status, data?.detail ?? data);
  }
  return data;
}

export const api = {
  login: (username, password) => {
    const form = new URLSearchParams();
    form.set("username", username);
    form.set("password", password);
    return fetch(`${BASE_URL}/auth/login`, { method: "POST", body: form }).then(async (res) => {
      const data = await res.json();
      if (!res.ok) throw new ApiError(res.status, data?.detail ?? data);
      return data;
    });
  },
  register: (username, password) => request("/auth/register", { method: "POST", body: { username, password } }),
  me: (token) => request("/auth/me", { token }),
  listUsers: (token) => request("/auth/users", { token }),
  setUserRole: (token, username, role) =>
    request(`/auth/users/${encodeURIComponent(username)}/role`, { method: "PUT", token, body: { role } }),

  chat: (token, query, topK = 5) => request("/chat", { method: "POST", token, body: { query, top_k: topK } }),

  upload: (token, file, allowedRoles) => {
    const form = new FormData();
    form.append("file", file);
    if (allowedRoles) form.append("allowed_roles", allowedRoles);
    return request("/upload", { method: "POST", token, body: form, isForm: true });
  },

  ingestSql: (token, connectionString, tableName, allowedRoles, rowLimit) =>
    request("/ingest/sql", {
      method: "POST",
      token,
      body: {
        connection_string: connectionString,
        table_name: tableName,
        allowed_roles: allowedRoles?.length ? allowedRoles : null,
        row_limit: rowLimit,
      },
    }),
};

export { ApiError };
