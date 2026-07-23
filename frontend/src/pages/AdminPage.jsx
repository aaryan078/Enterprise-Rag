import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";

const SUGGESTED_ROLES = ["employee", "hr", "finance", "engineering", "compliance", "admin"];

export default function AdminPage() {
  const { token } = useAuth();
  const [users, setUsers] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [savingUser, setSavingUser] = useState(null);

  function loadUsers() {
    setLoading(true);
    api
      .listUsers(token)
      .then(setUsers)
      .catch((err) => setError(err.detail || "Failed to load users"))
      .finally(() => setLoading(false));
  }

  useEffect(loadUsers, [token]);

  async function handleRoleChange(username, role) {
    setSavingUser(username);
    setError(null);
    try {
      await api.setUserRole(token, username, role);
      loadUsers();
    } catch (err) {
      setError(err.detail || "Failed to update role");
    } finally {
      setSavingUser(null);
    }
  }

  return (
    <div className="page">
      <h1>Users</h1>
      {error && <div className="error-banner">{error}</div>}
      {loading ? (
        <p className="hint">Loading...</p>
      ) : (
        <table className="user-table">
          <thead>
            <tr>
              <th>Username</th>
              <th>Role</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.username}>
                <td>{u.username}</td>
                <td>
                  <select
                    value={u.role}
                    disabled={savingUser === u.username}
                    onChange={(e) => handleRoleChange(u.username, e.target.value)}
                  >
                    {[...new Set([u.role, ...SUGGESTED_ROLES])].map((role) => (
                      <option key={role} value={role}>
                        {role}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
