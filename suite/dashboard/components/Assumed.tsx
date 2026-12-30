import { Button, Input, LoadingButton, Notice, Section, XIcon } from '@halfdesk/dashboard';
import { useState } from 'react';
import { plain, type Deck, type Entry } from '../lib/decks';
import { useNav } from '../lib/nav';
import { useFill } from '../pages/Slides';

export const assumed = (deck: Deck) => deck.numbers.filter((figure) => figure.kind === 'assumed');
const closed = new Set<string>(); // kept while the app is open

/** On the slides: that some numbers behind the deck are nobody's, and where to put the real ones. */
export function AssumedNote({ deck, entry }: { deck: Deck; entry: Entry }) {
  const [, again] = useState(0);
  const { show } = useNav();
  const count = assumed(deck).length;
  if (count === 0 || closed.has(entry.id)) return null;
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-md border border-border bg-bg-subtle py-2 pr-2 pl-4">
      <p className="min-w-0 flex-1 py-1 text-body text-pretty" style={{ minWidth: 240 }}>{count === 1 ? 'One number behind this deck is assumed: it isn’t yours, and no source has it.' : `${count} numbers behind this deck are assumed: they aren’t yours, and no source has them.`}</p>
      <Button size="sm" onClick={() => show('sources')}>Put in your own</Button>
      <Button size="sm" variant="ghost" aria-label="Close this note" onClick={() => { closed.add(entry.id); again((n) => n + 1); }}><XIcon /></Button>
    </div>
  );
}

/** Every assumed number, why it was set so, and a place for the real one. */
export function AssumedList({ deck, entry, locked }: { deck: Deck; entry: Entry; locked: boolean }) {
  const [mine, setMine] = useState<Record<string, string>>({});
  const fill = useFill(entry.id);
  const rows = assumed(deck);
  if (rows.length === 0) return null;
  const given = rows.filter((figure) => mine[figure.id]?.trim());
  const send = () =>
    fill
      .start(given.map((figure) => `${figure.label} (data point ${figure.id}) is ${mine[figure.id]!.trim()}. The deck assumed ${figure.text}.`).join('\n'))
      .then((ok) => ok && setMine({}));
  return (
    <Section title="Assumed" description="You didn’t give these and no source has them, so the deck set them itself. Put in the ones you know: every number worked out from them changes too, and the slides with it.">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (given.length > 0 && !locked && !fill.busy) void send();
        }}
      >
        <ul className="divide-y divide-border rounded-md border border-border">
          {rows.map((figure) => (
            <li key={figure.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-body">
              <div className="min-w-0 flex-1" style={{ minWidth: 240 }}>
                <label htmlFor={`mine-${figure.id}`} className="block text-pretty"><span className="font-medium">{figure.text}</span> {figure.label}</label>
                {figure.locator && <p className="mt-0.5 text-pretty text-fg-secondary">{plain(figure.locator)}</p>}
              </div>
              <div className="shrink-0" style={{ width: 180 }}>
                <Input id={`mine-${figure.id}`} value={mine[figure.id] ?? ''} disabled={locked} onChange={(event) => setMine((now) => ({ ...now, [figure.id]: event.target.value }))} placeholder="Your number" maxLength={80} />
              </div>
            </li>
          ))}
        </ul>
        {fill.error && <div className="mt-4"><Notice tone="failed">{fill.error}</Notice></div>}
        <div className="mt-4"><LoadingButton type="submit" loading={fill.busy} disabled={locked || given.length === 0}>Use my numbers</LoadingButton></div>
      </form>
    </Section>
  );
}
