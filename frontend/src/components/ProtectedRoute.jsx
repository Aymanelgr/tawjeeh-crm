import { Navigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import Loading from './Loading';

export default function ProtectedRoute({ children, roles = [] }) {
  const auth = useAuth();
  if (!auth.ready) return <Loading label="Initializing session…" />;
  if (!auth.authenticated) return <Navigate to="/login" replace />;
  if (roles.length && !auth.hasRole(...roles)) return <Navigate to="/unauthorized" replace />;
  return children;
}
