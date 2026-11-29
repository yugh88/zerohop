import { screen, within, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { GetHelp } from './GetHelp';
import { askVpn, autoVpn, laptopWithFix, mlDown, ticket } from '../test/fixtures';
import { ananya, calls, intent, lars, mockApi, renderInSession } from '../test/utils';
import type { AnalyzeResponse } from '../api/types';

const wait = { timeout: 3000 };

function analyzeReturns(r: AnalyzeResponse, extra: Parameters<typeof mockApi>[0] = []) {
  return mockApi([{ method: 'POST', path: '/intake/analyze', reply: () => ({ json: r }) }, ...extra]);
}

describe('Get help (treatment)', () => {
  it('a clear VPN text shows the routing line and the vpn_connectivity fields', async () => {
    analyzeReturns(autoVpn);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'AnyConnect stuck on connecting');
    expect(await screen.findByText(/Will go to/, {}, wait)).toBeInTheDocument();
    expect(screen.getByText('Network Operations')).toBeInTheDocument();
    expect(screen.getByLabelText(/Where are you connecting from\?/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Error message, if any/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Why?' }));
    expect(screen.getByText(/very sure/)).toBeInTheDocument();
  });

  it('an ambiguous text shows one question, and choosing an option reveals its fields', async () => {
    analyzeReturns(askVpn);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'vpn issue today');
    expect(await screen.findByText('Which is closest?', {}, wait)).toBeInTheDocument();
    expect(screen.getAllByRole('radio')).toHaveLength(3);
    expect(screen.queryByLabelText(/Where are you connecting from\?/)).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Send request' })).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("I have VPN but it won't connect or keeps dropping"));
    expect(screen.getByLabelText(/Where are you connecting from\?/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send request' })).toBeDisabled(); // required field still empty
    await userEvent.click(
      within(screen.getByLabelText(/Where are you connecting from\?/)).getByRole('radio', { name: 'Home Wi-Fi' }),
    );
    expect(screen.getByRole('button', { name: 'Send request' })).toBeEnabled();
  });

  it('choosing the access option shows the approval note with the manager', async () => {
    analyzeReturns(askVpn);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'vpn issue today');
    await userEvent.click(await screen.findByLabelText("I need VPN access I don't have yet", {}, wait));
    expect(screen.getByText(/This needs approval from your manager/)).toBeInTheDocument();
    expect(screen.getByText('Erik Lindqvist')).toBeInTheDocument();
  });

  it('"That fixed it" creates a self-resolved request and shows the done state', async () => {
    analyzeReturns(laptopWithFix, [
      {
        method: 'POST',
        path: '/intake/self-resolved',
        reply: () => ({ status: 201, json: ticket({ status: 'self_resolved', ref: 'ZH-10099' }) }),
      },
    ]);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'my laptop is really slow and the fan is loud');
    expect(await screen.findByText('Try this first: Laptop slow or freezing', {}, wait)).toBeInTheDocument();
    expect(screen.getAllByRole('listitem').length).toBeGreaterThanOrEqual(3);
    await userEvent.click(screen.getByRole('button', { name: 'That fixed it' }));
    expect(await screen.findByText('Glad that worked.')).toBeInTheDocument();
    const call = calls.find((c) => c.url === '/api/intake/self-resolved');
    expect(call?.body).toEqual({ analysisId: 'a-1', articleId: 'KB-201' });
  });

  it('a diagnostics correction is explained up front and asks for the corrected intent’s details', async () => {
    analyzeReturns({
      ...autoVpn,
      routedTeam: { key: 'iam_access', label: 'Identity & Access' },
      fields: intent('vpn_new_access').fields,
      privileged: true,
      check: {
        source: 'identity',
        findings: ['No VPN entitlement on account'],
        advice: [],
        corrected: { intent: 'vpn_new_access', label: 'New VPN access', because: 'No VPN entitlement on account' },
      },
    });
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), "VPN won't connect from home");
    expect(await screen.findByText(/We checked your account/, {}, wait)).toHaveTextContent(
      'no VPN entitlement on account',
    );
    expect(screen.getByText('Identity & Access')).toBeInTheDocument();
    expect(screen.getByLabelText(/Which VPN profile\?/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Business reason/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/Where are you connecting from\?/)).not.toBeInTheDocument();
    expect(screen.getByText(/This needs approval from your manager/)).toBeInTheDocument();
  });

  it('personal laptop findings are shown with self-service advice', async () => {
    analyzeReturns({
      ...laptopWithFix,
      check: {
        source: 'endpoint',
        findings: ['Not restarted for 21 days', '3 pending updates'],
        advice: [
          { code: 'restart', label: 'Restart the laptop', selfService: null },
          { code: 'disk_cleanup', label: 'Run disk clean-up (self-service)', selfService: 'disk_cleanup' },
        ],
        corrected: null,
      },
    });
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'my laptop is really slow');
    expect(await screen.findByText('We checked your laptop', {}, wait)).toBeInTheDocument();
    expect(screen.getByText('Not restarted for 21 days')).toBeInTheDocument();
    expect(screen.getByText('Tip: Restart the laptop')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Run disk clean-up (self-service)' }));
    expect(screen.getByRole('button', { name: 'Running…' })).toBeDisabled();
  });

  it('says when diagnostics answered the question instead of asking', async () => {
    analyzeReturns({ ...autoVpn, reason: 'diagnostics_disambiguated' });
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'vpn issue today');
    expect(await screen.findByText(/no need to ask you which one it is/, {}, wait)).toBeInTheDocument();
    expect(screen.queryByText('Which is closest?')).not.toBeInTheDocument();
  });

  it('pre-fills the asset tag from endpoint inventory, editable', async () => {
    analyzeReturns({
      ...autoVpn,
      routedTeam: { key: 'hardware_services', label: 'Hardware Services' },
      fields: intent('laptop_hardware').fields,
      prefill: { asset_tag: 'ER-204118' },
    });
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'battery is swollen');
    const input = await screen.findByLabelText(/Asset tag/, {}, wait);
    expect(input).toHaveValue('ER-204118');
    await userEvent.clear(input);
    await userEvent.type(input, 'ER-1');
    expect(input).toHaveValue('ER-1');
  });

  it('when ML is unavailable the panel quietly shows the category select, with no error', async () => {
    analyzeReturns(mlDown);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), "VPN won't connect from home");
    expect(await screen.findByLabelText(/Category/, {}, wait)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.queryByText(/Will go to/)).not.toBeInTheDocument();
  });

  it('sends the analysis id, answer and fields, with an Idempotency-Key, and shows the confirmation', async () => {
    analyzeReturns(autoVpn, [{ method: 'POST', path: '/tickets', reply: () => ({ status: 201, json: ticket() }) }]);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'AnyConnect stuck on connecting');
    await userEvent.click(
      within(await screen.findByLabelText(/Where are you connecting from\?/, {}, wait)).getByRole('radio', {
        name: 'Office',
      }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }));
    expect(await screen.findByText('Request sent to Network Operations')).toBeInTheDocument();
    const call = calls.find((c) => c.url === '/api/tickets' && c.method === 'POST')!;
    expect(call.body).toMatchObject({
      text: 'AnyConnect stuck on connecting',
      analysisId: 'a-1',
      fields: { network: 'Office' },
    });
    expect(call.headers['Idempotency-Key']).toMatch(/.{8,}/);
  });

  it('keeps the text and offers a retry when sending fails', async () => {
    analyzeReturns(autoVpn, [
      {
        method: 'POST',
        path: '/tickets',
        reply: () => ({ status: 503, json: { title: 'Unavailable', detail: 'Try later' } }),
      },
    ]);
    renderInSession(<GetHelp />, ananya);
    await userEvent.type(screen.getByLabelText('Describe the problem'), 'AnyConnect stuck on connecting');
    await userEvent.click(
      within(await screen.findByLabelText(/Where are you connecting from\?/, {}, wait)).getByRole('radio', {
        name: 'Office',
      }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Send request' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Try later');
    expect(screen.getByLabelText('Describe the problem')).toHaveValue('AnyConnect stuck on connecting');
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });
});

describe('Live analysis', () => {
  it('a newer keystroke cancels the older request and the last answer wins', async () => {
    let first = true;
    mockApi([
      {
        method: 'POST',
        path: '/intake/analyze',
        reply: (c) =>
          first
            ? ((first = false),
              new Promise((_, reject) =>
                c.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError'))),
              ))
            : { json: autoVpn },
      },
    ]);
    renderInSession(<GetHelp />, ananya);
    const box = screen.getByLabelText('Describe the problem');
    await userEvent.type(box, 'AnyConnect stuck');
    await waitFor(() => expect(calls.filter((c) => c.url === '/api/intake/analyze')).toHaveLength(1), wait);
    await userEvent.type(box, ' on connecting');
    expect(await screen.findByText(/Will go to/, {}, wait)).toBeInTheDocument();
    const analyses = calls.filter((c) => c.url === '/api/intake/analyze');
    expect(analyses).toHaveLength(2);
    expect(analyses[0]!.signal?.aborted).toBe(true);
    expect(analyses[1]!.body).toEqual({ text: 'AnyConnect stuck on connecting' });
  });
});

describe('Get help (control)', () => {
  it('the control persona sees the category select and no live panel', async () => {
    mockApi([]);
    renderInSession(<GetHelp />, lars);
    expect(screen.getByLabelText(/Category/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(/Description/), 'AnyConnect stuck on connecting');
    await new Promise((r) => setTimeout(r, 800));
    await waitFor(() => expect(calls.some((c) => c.url.includes('/intake/analyze'))).toBe(false));
    expect(screen.queryByText(/Will go to/)).not.toBeInTheDocument();
    expect(screen.queryByText('Which is closest?')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send request' })).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText(/Category/), 'vpn_access');
    expect(screen.getByRole('button', { name: 'Send request' })).toBeEnabled();
  });
});
