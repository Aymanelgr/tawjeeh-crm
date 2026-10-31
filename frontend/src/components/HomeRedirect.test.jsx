import { render, screen } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { useAuth } from '../auth/AuthContext';
import HomeRedirect from './HomeRedirect';

vi.mock('../auth/AuthContext', () => ({ useAuth: vi.fn() }));

function renderRedirect() {
  render(
    <MemoryRouter initialEntries={['/']}>
      <Routes>
        <Route path="/" element={<HomeRedirect />} />
        <Route path="/dashboard" element={<div>Dashboard destination</div>} />
        <Route path="/leads" element={<div>Leads destination</div>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe('HomeRedirect', () => {
  beforeEach(() => vi.clearAllMocks());

  it('sends administrators and managers to the dashboard', () => {
    useAuth.mockReturnValue({ hasRole: (...roles) => roles.includes('admin') });
    renderRedirect();
    expect(screen.getByText('Dashboard destination')).toBeInTheDocument();
  });

  it('sends sales agents to the leads page', () => {
    useAuth.mockReturnValue({ hasRole: () => false });
    renderRedirect();
    expect(screen.getByText('Leads destination')).toBeInTheDocument();
  });
});
