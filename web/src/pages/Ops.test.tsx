import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { Ops } from './Ops';
import { mockApi, renderInSession, yugh } from '../test/utils';

const settings = {
  modes: { vpn_access: 'AUTO', laptop_performance: 'SHADOW' },
  queuePolicy: 'size-aware',
  expectedWork: {},
  killSwitch: false,
  thresholdOverrides: {},
  treatmentShare: 0.5,
  pilotStart: '2026-10-17T09:00:00Z',
  pilotCategories: ['vpn_access', 'laptop_performance'],
  thresholds: [
    {
      intent: 'vpn_connectivity',
      label: 'VPN not connecting',
      pilot: true,
      fitted: 0.855,
      override: null,
      effective: 0.855,
    },
  ],
  mlAvailable: true,
  modelVersion: 'm-1',
  evaluation: { accuracy: 0.946 },
  audit: [],
};

describe('Ops', () => {
  it('shows an empty override (not "undefined") when there is none, and the modes', async () => {
    // Found in the demo: a missing override rendered as "undefined" with a validation error.
    mockApi([{ method: 'GET', path: '/admin/settings', reply: () => ({ json: settings }) }]);
    renderInSession(<Ops />, yugh, '/ops');
    const input = await screen.findByLabelText('Override for VPN not connecting');
    expect(input).toHaveValue('');
    expect(screen.queryByText('Enter a number')).not.toBeInTheDocument();
    expect(screen.getByRole('switch', { name: 'Kill switch' })).toHaveAttribute('aria-checked', 'false');
    expect(screen.getByRole('group', { name: 'Mode for Laptop performance' })).toHaveTextContent('Shadow');
    expect(screen.getByText(/Accuracy 94.6%/)).toBeInTheDocument();
    expect(screen.getByRole('group', { name: 'Queue order for the treatment arm' })).toHaveTextContent('Size-aware');
  });

  it('rejects an override below the fitted threshold before saving', async () => {
    mockApi([{ method: 'GET', path: '/admin/settings', reply: () => ({ json: settings }) }]);
    renderInSession(<Ops />, yugh, '/ops');
    const input = await screen.findByLabelText('Override for VPN not connecting');
    const { default: userEvent } = await import('@testing-library/user-event');
    await userEvent.type(input, '0.5');
    expect(screen.getByText('At least the fitted 0.85')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Save thresholds' })).toBeDisabled();
  });
});
