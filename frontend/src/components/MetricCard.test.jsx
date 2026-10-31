import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import MetricCard from './MetricCard';

describe('MetricCard', () => {
  it('renders a label and value', () => {
    render(<MetricCard label="Prospects" value="42" />);
    expect(screen.getByText('Prospects')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
  });
});
