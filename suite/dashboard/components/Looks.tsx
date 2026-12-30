import { LOOKS, type Look } from '../lib/decks';

type L = (typeof LOOKS)[number];

/** A slide of that look, small: title, bars with one in the accent, and the panel beside them. */
export function LookPicture({ look }: { look: L }) {
  const light = look.id === 'vivid' ? '#FFFFFF' : look.title;
  const bars = [52, 38, 74, 30];
  return (
    <svg viewBox="0 0 160 90" className="block w-full" aria-hidden>
      <rect width="160" height="90" fill="#fff" />
      <rect x="10" y="9" width="92" height="5" rx="1" fill={look.title} />
      <rect x="10" y="17" width="64" height="5" rx="1" fill={look.title} />
      {bars.map((width, i) => (
        <rect key={i} x="10" y={33 + i * 12} width={width} height="8" fill={i === 2 ? look.accent : i === 0 ? look.primary : look.bars} />
      ))}
      <rect x="106" y="30" width="44" height="50" fill={look.side} />
      <rect x="111" y="36" width="18" height="9" rx="1" fill={look.id === 'vivid' ? '#fff' : look.accent} />
      {[50, 56, 62, 68].map((y, i) => (
        <rect key={y} x="111" y={y} width={i % 2 ? 26 : 33} height="2.4" rx="1" fill={light} opacity="0.55" />
      ))}
    </svg>
  );
}

export function Looks({ value, onPick, disabled = false, columns = 4 }: { value: Look; onPick: (look: Look) => void; disabled?: boolean; columns?: number | 'fit' }) {
  return (
    <div role="radiogroup" aria-label="Look" className="grid gap-3" style={{ gridTemplateColumns: columns === 'fit' ? 'repeat(auto-fill, minmax(96px, 1fr))' : `repeat(${columns}, minmax(0, 1fr))` }}>
      {LOOKS.map((look) => {
        const on = look.id === value;
        return (
          <button key={look.id} type="button" role="radio" aria-checked={on} aria-label={look.name} title={look.says} disabled={disabled} onClick={() => !on && onPick(look.id)} className="min-w-0 text-left">
            <span className="block overflow-hidden rounded-sm" style={{ border: `1px solid ${on ? 'var(--fg)' : 'var(--border)'}`, boxShadow: on ? '0 0 0 1px var(--fg)' : undefined }}>
              <LookPicture look={look} />
            </span>
            <span className={`mt-1 block truncate text-caption ${on ? 'font-medium text-fg' : 'text-fg-secondary'}`}>{look.name}</span>
          </button>
        );
      })}
    </div>
  );
}
