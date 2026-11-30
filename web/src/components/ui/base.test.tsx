import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Button, Card, Chip, ChoiceChips, ToggleChip } from '.';

describe('Button', () => {
  it('is a real button that activates with Enter and Space, and never submits by accident', async () => {
    const onClick = vi.fn();
    render(
      <form onSubmit={() => onClick('submitted')}>
        <Button variant="primary" onClick={() => onClick('clicked')}>
          Send request
        </Button>
      </form>,
    );
    const b = screen.getByRole('button', { name: 'Send request' });
    expect(b).toHaveAttribute('type', 'button');
    await userEvent.tab();
    expect(b).toHaveFocus();
    await userEvent.keyboard('{Enter}');
    await userEvent.keyboard(' ');
    expect(onClick.mock.calls).toEqual([['clicked'], ['clicked']]);
  });

  it('is skipped by the keyboard and inert when disabled', async () => {
    const onClick = vi.fn();
    render(
      <>
        <Button disabled onClick={onClick}>
          Disabled
        </Button>
        <Button variant="dark">Next</Button>
      </>,
    );
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'Next' })).toHaveFocus();
    await userEvent.click(screen.getByRole('button', { name: 'Disabled' }));
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe('Card', () => {
  it('is a region named by its title, with the header as a heading', () => {
    render(
      <Card title="Open requests" action={<span>2</span>}>
        body
      </Card>,
    );
    const region = screen.getByRole('region', { name: 'Open requests' });
    expect(region).toHaveClass('glass');
    expect(screen.getByRole('heading', { name: 'Open requests' })).toBeInTheDocument();
  });

  it('has a dark contrast variant', () => {
    render(
      <Card title="No categories to pick." tone="dark">
        Just describe it.
      </Card>,
    );
    expect(screen.getByRole('region', { name: 'No categories to pick.' }).className).toMatch(/dark/);
  });
});

describe('Chip and ToggleChip', () => {
  it('status chips carry text, not only colour', () => {
    render(<Chip tone="ok">On target</Chip>);
    expect(screen.getByText('On target')).toBeInTheDocument();
  });

  it('a toggle chip exposes its state and toggles from the keyboard', async () => {
    function Choice() {
      const [on, setOn] = React.useState(false);
      return (
        <ToggleChip selected={on} onClick={() => setOn((x) => !x)}>
          Home Wi-Fi
        </ToggleChip>
      );
    }
    render(<Choice />);
    const chip = screen.getByRole('button', { name: 'Home Wi-Fi' });
    expect(chip).toHaveAttribute('aria-pressed', 'false');
    await userEvent.tab();
    await userEvent.keyboard('{Enter}');
    expect(chip).toHaveAttribute('aria-pressed', 'true');
    await userEvent.keyboard(' ');
    expect(chip).toHaveAttribute('aria-pressed', 'false');
  });
});

import * as React from 'react';

describe('ChoiceChips', () => {
  it('is a labelled radiogroup with one Tab stop; arrow keys move and select', async () => {
    function Network() {
      const [v, setV] = React.useState('');
      return (
        <>
          <span id="net-label">Where are you connecting from?</span>
          <ChoiceChips labelledBy="net-label" options={['Home Wi-Fi', 'Office']} value={v} onChange={setV} />
        </>
      );
    }
    render(<Network />);
    const group = screen.getByRole('radiogroup', { name: 'Where are you connecting from?' });
    expect(within(group).getAllByRole('radio')).toHaveLength(2);
    await userEvent.tab();
    expect(within(group).getByRole('radio', { name: 'Home Wi-Fi' })).toHaveFocus();
    await userEvent.keyboard('{ArrowRight}');
    expect(within(group).getByRole('radio', { name: 'Office' })).toHaveAttribute('aria-checked', 'true');
    expect(within(group).getByRole('radio', { name: 'Office' })).toHaveFocus();
    await userEvent.click(within(group).getByRole('radio', { name: 'Home Wi-Fi' }));
    expect(within(group).getByRole('radio', { name: 'Home Wi-Fi' })).toHaveAttribute('aria-checked', 'true');
  });
});
