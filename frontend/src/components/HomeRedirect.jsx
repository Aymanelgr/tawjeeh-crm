import { Navigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';

export default function HomeRedirect() {
  const auth = useAuth();
  if (auth.hasRole('admin', 'manager')) return <Navigate to="/dashboard" replace />;
  return <Navigate to="/leads" replace />;
}
