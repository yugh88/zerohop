import { forwardRef, type ButtonHTMLAttributes } from 'react';
import { cx } from './cx';
import s from './Button.module.css';

export type ButtonVariant = 'primary' | 'dark' | 'ghost' | 'danger' | 'link';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  /** primary = terracotta (the screen's main action) · dark = cocoa · ghost = translucent white (default) ·
   * danger = destructive · link = inline text action */
  variant?: ButtonVariant;
  size?: 'small' | 'large';
  /** Stretch to the container width (mobile sheets). */
  block?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'ghost', size, block, className, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cx(s.button, s[variant], size && s[size], block && s.block, className)}
      {...rest}
    />
  );
});
