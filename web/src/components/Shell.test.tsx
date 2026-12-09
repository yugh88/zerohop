import { act, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Shell } from './Shell';
import { ananya, mockApi, rahul, renderInSession, yugh } from '../test/utils';

/** matchMedia for a given viewport width, evaluating (min-width: N px) queries. */
function viewport(width: number) {
  const listeners = new Set<() => void>();
  vi.stubGlobal(
    'matchMedia',
    vi.fn((query: string) => {
      const min = Number(/min-width:\s*(\d+)px/.exec(query)?.[1] ?? 0);
      return {
        matches: width >= min,
        media: query,
        addEventListener: (_: string, l: () => void) => listeners.add(l),
        removeEventListener: (_: string, l: () => void) => listeners.delete(l),
      };
    }),
  );
  window.matchMedia = globalThis.matchMedia;
}

afterEach(() => {
  vi.unstubAllGlobals();
  // @ts-expect-error jsdom has no matchMedia by default
  delete window.matchMedia;
});

const api = () =>
  mockApi([
    { method: 'GET', path: '/demo/personas', reply: () => ({ json: [] }) },
    { method: 'GET', path: '/tickets', reply: () => ({ json: { items: [], page: 0, size: 50, total: 0 } }) },
    { method: 'GET', path: '/approvals/count', reply: () => ({ json: { pending: 3 } }) },
    {
      method: 'GET',
      path: '/dashboard/summary',
      reply: () => ({
        json: { pilotStart: '2026-10-19T00:00:00Z', dataUntil: '2026-11-30T00:00:00Z', kpis: [], categories: [] },
      }),
    },
  ]);

describe('App shell', () => {
  it('at 1440 px shows the sidebar with only the groups this role has, and marks the active page', () => {
    viewport(1440);
    api();
    renderInSession(<Shell>page</Shell>, ananya, '/requests');
    const nav = screen.getByRole('navigation', { name: 'Main' });
    expect(within(nav).getByText('Employee')).toBeInTheDocument();
    expect(within(nav).queryByText('Resolve')).not.toBeInTheDocument();
    expect(within(nav).queryByText('Pilot')).not.toBeInTheDocument();
    expect(within(nav).getByRole('link', { name: /My requests/ })).toHaveAttribute('aria-current', 'page');
    expect(within(nav).getByRole('link', { name: /Get help/ })).not.toHaveAttribute('aria-current');
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Employee/My requests');
    expect(screen.getByText('Ananya Iyer')).toBeInTheDocument();
  });

  it('collapses to a 76 px icon rail at 1199 px: labels hidden, names kept for assistive tech', () => {
    viewport(1199);
    api();
    renderInSession(<Shell>page</Shell>, rahul, '/queue');
    expect(screen.getByTestId('sidebar')).toHaveAttribute('data-compact', 'true');
    const queue = screen.getByRole('link', { name: 'Queue' });
    expect(queue).toHaveAttribute('title', 'Queue');
    expect(queue).toHaveAttribute('aria-current', 'page');
    expect(within(queue).queryByText('Queue')).not.toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toBeInTheDocument();
    expect(screen.getByRole('searchbox', { name: 'Search tickets' })).toBeInTheDocument();
  });

  it('switches to a bottom tab bar below 768 px (no sidebar)', () => {
    viewport(767);
    api();
    renderInSession(<Shell>page</Shell>, ananya, '/');
    expect(screen.queryByTestId('sidebar')).not.toBeInTheDocument();
    const tabs = screen.getByRole('navigation', { name: 'Main' });
    expect(
      within(tabs)
        .getAllByRole('link')
        .map((l) => l.textContent),
    ).toEqual(['Get help', 'My requests']);
    expect(within(tabs).getByRole('link', { name: 'Get help' })).toHaveAttribute('aria-current', 'page');
  });

  it('follows the viewport when it changes', () => {
    let width = 1440;
    const listeners = new Set<() => void>();
    window.matchMedia = vi.fn((query: string) => ({
      get matches() {
        return width >= Number(/min-width:\s*(\d+)px/.exec(query)?.[1] ?? 0);
      },
      media: query,
      addEventListener: (_: string, l: () => void) => listeners.add(l),
      removeEventListener: (_: string, l: () => void) => listeners.delete(l),
    })) as unknown as typeof window.matchMedia;
    api();
    renderInSession(<Shell>page</Shell>, ananya, '/');
    expect(screen.getByTestId('sidebar')).not.toHaveAttribute('data-compact');
    width = 1000;
    act(() => listeners.forEach((l) => l()));
    expect(screen.getByTestId('sidebar')).toHaveAttribute('data-compact', 'true');
    width = 390;
    act(() => listeners.forEach((l) => l()));
    expect(screen.queryByTestId('sidebar')).not.toBeInTheDocument();
  });

  it('offers the guided tour in the demo on every layout: sidebar card, rail tile, phone header button', async () => {
    for (const width of [1440, 1199, 767]) {
      viewport(width);
      api();
      const { unmount } = renderInSession(<Shell>page</Shell>, ananya, '/');
      const tour = await screen.findByRole('link', { name: /How it works/ });
      expect(tour).toHaveAttribute('href', '/tour');
      if (width === 1440) expect(tour).toHaveTextContent('2-min scroll tour');
      else expect(tour).toHaveAttribute('title', 'How it works');
      expect(screen.getByTestId('switch-hint')).toBeInTheDocument(); // the persona row says it opens a switcher
      if (width < 768) expect(screen.queryByTestId('sidebar')).not.toBeInTheDocument();
      else expect(within(screen.getByTestId('sidebar')).getByRole('link', { name: /How it works/ })).toBe(tour);
      unmount();
      vi.unstubAllGlobals();
    }
  });

  it('links to the source on GitHub on every layout, in a new tab', () => {
    for (const width of [1440, 1199, 767]) {
      viewport(width);
      api();
      const { unmount } = renderInSession(<Shell>page</Shell>, ananya, '/');
      const links = screen.getAllByRole('link', { name: /Source code on GitHub/ });
      // sidebar card + top-bar pill; rail tile + pill; phone header mark + card at the foot of the page
      expect(links).toHaveLength(2);
      for (const l of links) {
        expect(l).toHaveAttribute('href', 'https://github.com/yugh88/zerohop');
        expect(l).toHaveAttribute('target', '_blank');
        expect(l).toHaveAttribute('rel', 'noopener noreferrer');
      }
      if (width < 768) expect(within(screen.getByRole('main')).getByRole('link', { name: /GitHub/ })).toBeVisible();
      unmount();
      vi.unstubAllGlobals();
    }
  });

  it('hides the tour entry outside the demo', async () => {
    viewport(1440);
    mockApi([
      { method: 'GET', path: '/demo/personas', reply: () => ({ status: 404, json: { title: 'Not found' } }) },
      { method: 'GET', path: '/tickets', reply: () => ({ json: { items: [], page: 0, size: 50, total: 0 } }) },
    ]);
    renderInSession(<Shell>page</Shell>, ananya, '/');
    expect(await screen.findByText('Ananya Iyer')).toBeInTheDocument();
    await act(() => new Promise((r) => setTimeout(r, 20)));
    expect(screen.queryByRole('link', { name: /How it works/ })).not.toBeInTheDocument();
    expect(screen.queryByTestId('switch-hint')).not.toBeInTheDocument();
  });

  it('shows the pilot progress card to admins only, with the current week', async () => {
    viewport(1440);
    api();
    renderInSession(<Shell>page</Shell>, yugh, '/dashboard');
    expect(await screen.findByRole('progressbar', { name: 'Pilot progress' })).toHaveAttribute('aria-valuenow', '7');
    expect(screen.getByText('week 7 of 12')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Dashboard/ })).toHaveAttribute('aria-current', 'page');
  });

  it('shows count badges with a spoken label', async () => {
    viewport(1440);
    api();
    renderInSession(<Shell>page</Shell>, { ...ananya, roles: ['employee', 'approver'] }, '/approvals');
    expect(await screen.findByLabelText('3 waiting')).toHaveTextContent('3');
  });
});
