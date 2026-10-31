import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth/AuthContext';
import HomeRedirect from './components/HomeRedirect';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import AccountPage from './pages/AccountPage';
import ChatPage from './pages/ChatPage';
import DashboardPage from './pages/DashboardPage';
import LandingPagesPage from './pages/LandingPagesPage';
import LeadDetailPage from './pages/LeadDetailPage';
import LeadsPage from './pages/LeadsPage';
import LoginPage from './pages/LoginPage';
import PasswordHelpPage from './pages/PasswordHelpPage';
import ProductsPage from './pages/ProductsPage';
import PublicLandingPage from './pages/PublicLandingPage';
import SystemPage from './pages/SystemPage';
import UsersPage from './pages/UsersPage';
import UnauthorizedPage from './pages/UnauthorizedPage';

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/p/:slug" element={<PublicLandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/password-help" element={<PasswordHelpPage />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />
          <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
            <Route index element={<HomeRedirect />} />
            <Route path="account" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><AccountPage /></ProtectedRoute>} />
            <Route path="dashboard" element={<ProtectedRoute roles={['admin', 'manager']}><DashboardPage /></ProtectedRoute>} />
            <Route path="leads" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><LeadsPage /></ProtectedRoute>} />
            <Route path="leads/:id" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><LeadDetailPage /></ProtectedRoute>} />
            <Route path="products" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><ProductsPage /></ProtectedRoute>} />
            <Route path="landing-pages" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><LandingPagesPage /></ProtectedRoute>} />
            <Route path="chat" element={<ProtectedRoute roles={['admin', 'manager', 'sales_agent']}><ChatPage /></ProtectedRoute>} />
            <Route path="users" element={<ProtectedRoute roles={['admin']}><UsersPage /></ProtectedRoute>} />
            <Route path="system" element={<ProtectedRoute roles={['admin']}><SystemPage /></ProtectedRoute>} />
          </Route>
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
