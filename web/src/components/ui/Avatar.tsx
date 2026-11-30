import { cx } from './cx';
import s from './Avatar.module.css';

const GRADIENTS = ['terracotta', 'indigo', 'rose', 'sage', 'amber', 'plum'] as const;
const BY_ROLE: Record<string, (typeof GRADIENTS)[number]> = {
  employee: 'terracotta',
  agent: 'terracotta',
  approver: 'terracotta',
  admin: 'terracotta',
};

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] ?? '') + (parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? '') : '')).toUpperCase();
}

function hash(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
  return Math.abs(h);
}

/** Initials on a gradient: by role for the signed-in persona, by a stable hash of the id for everyone else. */
export function Avatar({
  name,
  id,
  role,
  size = 'md',
  className,
}: {
  name: string;
  id?: string;
  role?: string;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}) {
  const g = (role && BY_ROLE[role]) || GRADIENTS[hash(id ?? name) % GRADIENTS.length]!;
  return (
    <span className={cx(s.avatar, s[g], s[size], className)} aria-hidden="true" data-gradient={g}>
      {initials(name)}
    </span>
  );
}
