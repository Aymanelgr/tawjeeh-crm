import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { useAuth } from '../auth/AuthContext';
import ProtectedRoute from './ProtectedRoute';

vi.mock('../auth/AuthContext', () => ({ useAuth: vi.fn() }));

function renderProtected(auth, roles = []) {
  useAuth.mockReturnValue(auth);
  render(
    <MemoryRouter initialEntries={['/private']}>
      <Routes>
        <Route
          path="/private"
          element={(
            <ProtectedRoute roles={roles}>
              <div>Protected content</div>
            </ProtectedRoute>
          )}
        />
        <Route path="/login" element={<div>Login destination</div>} />
        <Route path="/unauthorized" element={<div>Unauthorized destination</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('ProtectedRoute', () => {
  beforeEach(() => vi.clearAllMocks());

  it('shows a loading state while Keycloak initializes', () => {
    renderProtected({ ready: false, authenticated: false, hasRole: () => false });
    expect(screen.getByText('Initializing session…')).toBeInTheDocument();
  });

  it('redirects unauthenticated users to login', () => {
    renderProtected({ ready: true, authenticated: false, hasRole: () => false });
    expect(screen.getByText('Login destination')).toBeInTheDocument();
  });

  it('redirects users without an allowed role', () => {
    renderProtected({ ready: true, authenticated: true, hasRole: () => false }, ['admin']);
    expect(screen.getByText('Unauthorized destination')).toBeInTheDocument();
  });

  it('renders content when authentication and authorization succeed', () => {
    renderProtected({ ready: true, authenticated: true, hasRole: () => true }, ['manager']);
    expect(screen.getByText('Protected content')).toBeInTheDocument();
  });
});
