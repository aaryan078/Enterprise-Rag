import { Navigate, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import NavBar from "./NavBar";

export function ProtectedRoute({ adminOnly = false }) {
  const { user, token, loading } = useAuth();

  if (loading) return null;
  if (!token || !user) return <Navigate to="/login" replace />;
  if (adminOnly && user.role !== "admin") return <Navigate to="/chat" replace />;

  return (
    <div className="app-shell">
      <NavBar />
      <Outlet />
    </div>
  );
}
