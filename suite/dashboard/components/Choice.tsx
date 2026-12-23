import type { ReactNode } from 'react';

/** One card of a radio group: what it is, and one line on it. */
export function Choice({ on, title, text, aside, onPick, disabled = false }: { on: boolean; title: string; text: string; aside?: ReactNode; onPick: () => void; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={on}
      disabled={disabled}
      onClick={() => !on && onPick()}
      className="flex w-full min-w-0 items-start gap-3 rounded-md p-3 text-left hover:bg-bg-subtle transition-colors duration-120"
      style={{ border: `1px solid ${on ? 'var(--fg)' : 'var(--border)'}`, boxShadow: on ? 'inset 0 0 0 1px var(--fg)' : undefined }}
    >
      <span aria-hidden className="mt-0.5 flex shrink-0 items-center justify-center rounded-full" style={{ width: 16, height: 16, border: `1.5px solid ${on ? 'var(--fg)' : 'var(--border-strong)'}` }}>
        {on && <span className="rounded-full" style={{ width: 8, height: 8, background: 'var(--fg)' }} />}
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-baseline justify-between gap-3">
          <span className="text-body font-medium">{title}</span>
          {aside && <span className="shrink-0 text-caption text-fg-tertiary">{aside}</span>}
        </span>
        <span className="mt-0.5 block text-body text-pretty text-fg-secondary">{text}</span>
      </span>
    </button>
  );
}

/** Small round choices that fill a field. */
export function Chips({ options, value, onPick }: { options: string[]; value: string; onPick: (option: string) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          onClick={() => onPick(option)}
          className="rounded-full border border-border-strong px-3 py-1 text-label hover:bg-bg-muted transition-colors duration-120"
          style={value === option ? { background: 'var(--inverse-bg, #171717)', color: 'var(--inverse-fg, #fff)' } : undefined}
        >
          {option}
        </button>
      ))}
    </div>
  );
}
