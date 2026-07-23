import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function NavBar() {
  const { user, logout } = useAuth();

  return (
    <nav className="navbar">
      <div className="navbar-links">
        <NavLink to="/chat" className="navbar-brand">
          Enterprise RAG
        </NavLink>
        <NavLink to="/chat" className={({ isActive }) => (isActive ? "active" : "")}>
          Chat
        </NavLink>
        <NavLink to="/upload" className={({ isActive }) => (isActive ? "active" : "")}>
          Ingest
        </NavLink>
        {user?.role === "admin" && (
          <NavLink to="/admin" className={({ isActive }) => (isActive ? "active" : "")}>
            Admin
          </NavLink>
        )}
      </div>
      <div className="navbar-user">
        {user && (
          <>
            <span>{user.username}</span>
            <span className="role-badge">{user.role}</span>
            <button className="btn" onClick={logout}>
              Log out
            </button>
          </>
        )}
      </div>
    </nav>
  );
}
