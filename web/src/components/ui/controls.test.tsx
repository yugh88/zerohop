import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { ProgressRing, SegmentedControl, Switch } from '.';

function Seg() {
  const [v, setV] = useState<'both' | 'vpn' | 'laptop'>('both');
  return (
    <SegmentedControl
      label="Category"
      value={v}
      onChange={setV}
      options={[
        { value: 'both', label: 'Both' },
        { value: 'vpn', label: 'VPN access' },
        { value: 'laptop', label: 'Laptop' },
      ]}
    />
  );
}

describe('SegmentedControl', () => {
  it('is a labelled group of pressed/unpressed buttons', async () => {
    render(<Seg />);
    const group = screen.getByRole('group', { name: 'Category' });
    expect(within(group).getByRole('button', { name: 'Both' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.click(within(group).getByRole('button', { name: 'Laptop' }));
    expect(within(group).getByRole('button', { name: 'Laptop' })).toHaveAttribute('aria-pressed', 'true');
    expect(within(group).getByRole('button', { name: 'Both' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('takes one Tab stop and moves the selection with the arrow keys (wrapping)', async () => {
    render(
      <>
        <Seg />
        <button type="button">after</button>
      </>,
    );
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'Both' })).toHaveFocus();
    await userEvent.keyboard('{ArrowRight}');
    expect(screen.getByRole('button', { name: 'VPN access' })).toHaveFocus();
    expect(screen.getByRole('button', { name: 'VPN access' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.keyboard('{ArrowLeft}{ArrowLeft}');
    expect(screen.getByRole('button', { name: 'Laptop' })).toHaveAttribute('aria-pressed', 'true');
    await userEvent.tab();
    expect(screen.getByRole('button', { name: 'after' })).toHaveFocus();
  });
});

describe('Switch', () => {
  it('is a named switch that toggles with Space and Enter', async () => {
    const onChange = vi.fn();
    const { rerender } = render(<Switch checked={false} onChange={onChange} label="Kill switch" danger />);
    const sw = screen.getByRole('switch', { name: 'Kill switch' });
    expect(sw).toHaveAttribute('aria-checked', 'false');
    sw.focus();
    await userEvent.keyboard(' ');
    expect(onChange).toHaveBeenLastCalledWith(true);
    rerender(<Switch checked onChange={onChange} label="Kill switch" danger />);
    expect(sw).toHaveAttribute('aria-checked', 'true');
    expect(sw.className).toMatch(/danger/);
    await userEvent.keyboard('{Enter}');
    expect(onChange).toHaveBeenLastCalledWith(false);
  });
});

describe('ProgressRing', () => {
  it('announces its value through the label, clamped to 0..1', () => {
    render(<ProgressRing value={1.4} label="97% model confidence" center="97%" />);
    const ring = screen.getByRole('img', { name: '97% model confidence' });
    expect(ring.style.getPropertyValue('--v')).toBe('360deg');
  });
});
