// Inline stroke icons (24 px grid, 1.8 px stroke, currentColor). Decorative: always paired with a text label.
const PATHS = {
  help: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z M9.6 9.2a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.6 M12 17h.01',
  bookmark: 'M6.5 3.5h11v17l-5.5-4-5.5 4z',
  list: 'M4 6.5h16 M4 12h16 M4 17.5h10',
  shield: 'M12 3 4.5 6v5.5c0 4.6 3.2 8.2 7.5 9.5 4.3-1.3 7.5-4.9 7.5-9.5V6z M8.8 12.2l2.2 2.2 4.2-4.4',
  chart: 'M4 20.5h16 M7 17V11 M11 17V7 M15 17v-4 M19 17V9',
  gear: 'M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z M12 2.8v2.4 M12 18.8v2.4 M2.8 12h2.4 M18.8 12h2.4 M5.5 5.5l1.7 1.7 M16.8 16.8l1.7 1.7 M5.5 18.5l1.7-1.7 M16.8 7.2l1.7-1.7',
  search: 'M11 18.5a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15Z m5.3-2.2 4.2 4.2',
  arrow: 'M5 12h14 M13 6l6 6-6 6',
  check: 'M5 12.5l4.5 4.5L19 7.5',
  close: 'M6 6l12 12 M18 6 6 18',
  power: 'M12 3v8 M7.1 6.3a7.5 7.5 0 1 0 9.8 0',
  clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z M12 7.5V12l3 2',
  repeat: 'M17 3.5l3 3-3 3 M4 11v-1.5a3 3 0 0 1 3-3h13 M7 20.5l-3-3 3-3 M20 13v1.5a3 3 0 0 1-3 3H4',
  star: 'M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8-4.3-4.1 5.9-.9z',
  duplicate: 'M8.5 8.5h10v10h-10z M15.5 8.5v-3h-10v10h3',
  wrench: 'M14.7 6.3a4 4 0 0 0-5.2 5.2L4 17l3 3 5.5-5.5a4 4 0 0 0 5.2-5.2l-2.5 2.5-2.5-.5-.5-2.5z',
  bolt: 'M13 3 5 13.5h6L10 21l8-10.5h-6z',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8Z M4.5 20.5a7.5 7.5 0 0 1 15 0',
  laptop: 'M5 6h14v9H5z M3 18.5h18',
  chevrons: 'M8 9.5l4-4 4 4 M8 14.5l4 4 4-4',
  sparkle:
    'M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z M18.5 15.5l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8z',
  wifi: 'M2.5 9a14 14 0 0 1 19 0 M5.5 12.5a9.5 9.5 0 0 1 13 0 M8.8 16a4.8 4.8 0 0 1 6.4 0 M12 19.5h.01',
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 19, className }: { name: IconName; size?: number; className?: string }) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={PATHS[name]} />
    </svg>
  );
}
