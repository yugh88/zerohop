import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it } from 'vitest';
import { BottomSheet, Button, Dialog, Drawer, type OverlayProps } from '.';

function Harness({ As }: { As: (p: OverlayProps) => JSX.Element }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)}>Open</Button>
      {open && (
        <As title="Re-route ZH-1" onClose={() => setOpen(false)} footer={<Button>Save</Button>}>
          <label>
            Note <input />
          </label>
          <Button>Middle</Button>
        </As>
      )}
    </>
  );
}

describe.each([
  ['Dialog', Dialog],
  ['BottomSheet', BottomSheet],
  ['Drawer', Drawer],
] as const)('%s', (_, As) => {
  it('is a labelled modal dialog that takes focus, traps Tab and returns focus on Escape', async () => {
    render(<Harness As={As} />);
    const opener = screen.getByRole('button', { name: 'Open' });
    await userEvent.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'Re-route ZH-1' });
    expect(dialog).toHaveAttribute('aria-modal', 'true');
    expect(screen.getByRole('textbox', { name: 'Note' })).toHaveFocus();
    for (let i = 0; i < 6; i++) {
      await userEvent.tab();
      expect(dialog.contains(document.activeElement)).toBe(true);
    }
    await userEvent.tab({ shift: true });
    expect(dialog.contains(document.activeElement)).toBe(true);
    await userEvent.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });

  it('closes when the scrim is clicked, not when the panel is', async () => {
    render(<Harness As={As} />);
    await userEvent.click(screen.getByRole('button', { name: 'Open' }));
    await userEvent.click(screen.getByRole('dialog'));
    expect(screen.getByRole('dialog')).toBeInTheDocument();
    await userEvent.click(document.querySelector('[data-testid$="-scrim"]')!);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});

describe('Drawer', () => {
  it('has a named close button', async () => {
    render(<Harness As={Drawer} />);
    await userEvent.click(screen.getByRole('button', { name: 'Open' }));
    await userEvent.click(screen.getByRole('button', { name: 'Close Re-route ZH-1' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
