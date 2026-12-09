import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { ananya, mockApi, renderApp, taxonomy } from '../test/utils';
import { loadPersona, savePersona } from '../persona/storage';
import { markTourSeen, shouldLandOnTour, tourSeen } from './firstVisit';
import { span } from './scroll';

const personas = [
  {
    id: 'u-emp-6',
    name: 'Ananya Iyer',
    title: 'RAN Software Engineer',
    roles: ['employee'],
    team: null,
    arm: 'TREATMENT',
  },
  {
    id: 'u-agent-net',
    name: 'Rahul Nair',
    title: 'Network Engineer',
    roles: ['agent'],
    team: 'network_ops',
    arm: null,
  },
  { id: 'u-unknown', name: 'Not In The Tour', title: null, roles: ['employee'], team: null, arm: null },
];

const team = (key: string) => taxonomy.teams.find((t) => t.key === key)!.label;

describe('first visit', () => {
  // Runs first: persona storage keeps an in-memory copy for the rest of this file once a persona is saved.
  it('lands on the tour only at the app root, before anyone is chosen and before the tour was seen', () => {
    expect(loadPersona()).toBeNull();
    expect(shouldLandOnTour('/')).toBe(true);
    expect(shouldLandOnTour('/queue')).toBe(false);
    expect(shouldLandOnTour('/approvals/act')).toBe(false);
    markTourSeen();
    expect(tourSeen()).toBe(true);
    expect(shouldLandOnTour('/')).toBe(false);
    window.localStorage.clear();
    savePersona('u-emp-6');
    expect(shouldLandOnTour('/')).toBe(false);
  });
});

describe('scene progress', () => {
  it('maps a sub-range of a scene onto 0..1 and clamps outside it', () => {
    expect(span(0.1, 0.2, 0.6)).toBe(0);
    expect(span(0.4, 0.2, 0.6)).toBeCloseTo(0.5);
    expect(span(0.9, 0.2, 0.6)).toBe(1);
  });
});

describe('Tour', () => {
  it('renders the whole story outside the shell, with labels from the shared taxonomy', async () => {
    mockApi([{ method: 'GET', path: '/demo/personas', reply: () => ({ json: personas }) }]);
    renderApp('/tour');
    expect(await screen.findByRole('heading', { level: 1, name: /Right the first time/ })).toBeInTheDocument();
    for (const name of [
      /One ticket in three lands wrong/,
      /Two categories/,
      /The model reads it/,
      /A confident wrong answer is worse than a question/,
      /The account says something else/,
      /nobody has to work/,
      /Granting access needs a person/,
      /trusted, and switched off/,
      /randomised A\/B test/,
      /Four layers/,
      /Now try it/,
    ]) {
      expect(screen.getByRole('heading', { level: 2, name })).toBeInTheDocument();
    }
    expect(screen.queryByTestId('sidebar')).not.toBeInTheDocument();
    // pilot categories and the one question come from contracts/taxonomy.json
    for (const key of taxonomy.pilotCategories) {
      const label = taxonomy.categories.find((c) => c.key === key)!.label;
      expect(screen.getByRole('heading', { name: new RegExp(label) })).toBeInTheDocument();
    }
    expect(screen.getByText(taxonomy.intents.find((i) => i.key === 'vpn_new_access')!.question)).toBeInTheDocument();
    expect(tourSeen()).toBe(true);
  });

  it('shows every scene in its finished state when it cannot animate (no layout, no IntersectionObserver)', async () => {
    mockApi([{ method: 'GET', path: '/demo/personas', reply: () => ({ json: personas }) }]);
    const { container } = renderApp('/tour');
    await screen.findByRole('heading', { level: 1 });
    expect(screen.getByText('3 hops so far')).toBeInTheDocument();
    expect(screen.getByText('Approved by Erik Lindqvist')).toBeInTheDocument();
    expect(screen.getByText('none on this account')).toBeInTheDocument();
    const checks = within(screen.getByRole('list', { name: 'Account checks' })).getAllByRole('listitem');
    expect(checks.every((li) => !li.textContent?.includes('checking'))).toBe(true);
    const reveal = container.querySelectorAll('[data-reveal]');
    expect(reveal.length).toBeGreaterThan(10);
    reveal.forEach((el) => expect(el).toHaveAttribute('data-shown'));
    // counters show their final values to screen readers
    expect(screen.getAllByText('1.5%').some((el) => el.classList.contains('visually-hidden'))).toBe(true);
    const reading = screen.getByRole('region', { name: /The model reads it/ });
    expect(within(reading).getByText(/Will go to/)).toHaveTextContent(team('network_ops'));
  });

  it('opens the app as the chosen persona, only for personas the demo offers', async () => {
    mockApi([
      { method: 'GET', path: '/demo/personas', reply: () => ({ json: personas }) },
      { method: 'GET', path: '/me', reply: () => ({ json: ananya }) },
      { method: 'GET', path: '/taxonomy', reply: () => ({ json: taxonomy }) },
    ]);
    renderApp('/tour');
    const open = await screen.findByRole('button', { name: /Open as Ananya/ });
    expect(screen.getByRole('button', { name: /Open as Rahul/ })).toBeInTheDocument();
    expect(screen.queryByText('Not In The Tour')).not.toBeInTheDocument();
    await userEvent.click(open);
    expect(loadPersona()).toBe('u-emp-6');
    expect(await screen.findByRole('heading', { name: "What's going on?" })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /How it works/ })).toHaveAttribute('href', '/tour');
  });

  it('says the demo is waking up instead of showing nothing while personas load', async () => {
    mockApi([{ method: 'GET', path: '/demo/personas', reply: () => new Promise(() => {}) }]);
    renderApp('/tour');
    expect(await screen.findByText(/Waking the demo up/)).toHaveAttribute('role', 'status');
    expect(screen.getByRole('link', { name: /Open the app/ })).toHaveAttribute('href', '/');
  });

  it('points to the source on GitHub from the nav and from the closing section', async () => {
    mockApi([{ method: 'GET', path: '/demo/personas', reply: () => new Promise(() => {}) }]);
    renderApp('/tour');
    const links = await screen.findAllByRole('link', { name: /Source code on GitHub/ });
    expect(links).toHaveLength(2);
    links.forEach((l) => expect(l).toHaveAttribute('href', 'https://github.com/yugh88/zerohop'));
    expect(screen.getByRole('heading', { name: /open on GitHub/ })).toBeInTheDocument();
  });

  it('says so when the live demo is unreachable', async () => {
    mockApi([{ method: 'GET', path: '/demo/personas', reply: () => ({ status: 503, json: { title: 'Down' } }) }]);
    renderApp('/tour');
    expect(await screen.findByText(/not reachable/)).toHaveAttribute('role', 'status');
  });
});
