import { Button, CheckIcon, formatDuration, Spinner, stopRun, useFiles, useJsonFile, useNow, type RunInfo } from '@halfdesk/dashboard';
import { useState } from 'react';
import { faceOf, pictureOf, useDeck, useDecks, type Deck } from '../lib/decks';

const TITLES: Record<string, string> = { 'new-deck': 'Writing the storyline', 'build-deck': 'Building the deck', 'change-slide': 'Changing a slide', 'change-deck': 'Changing the deck', 'fill-gaps': 'Looking for open numbers' };

type Step = { id: string; title: string; now: string };
const STORY: Step[] = [
  { id: 'read', title: 'Brief', now: 'Reading the brief and working out the answer' },
  { id: 'story', title: 'Storyline', now: 'Tightening the titles' },
];
const BUILD: Step[] = [
  { id: 'data', title: 'Data', now: 'Finding the numbers' },
  { id: 'slides', title: 'Slides', now: 'Writing the slides' },
  { id: 'check', title: 'Check', now: 'Checking every number and its source' },
];

function where(run: RunInfo, deck: Deck | undefined, straight: boolean): { steps: Step[]; at: number } {
  const content = deck?.slides.filter((slide) => slide.role === 'content') ?? [];
  const written = content.filter((slide) => slide.status !== 'ghost').length;
  const build = content.length > 0 && written === content.length ? 2 : written > 0 ? 1 : 0;
  if (run.workflow === 'new-deck') {
    if (!straight) return { steps: STORY, at: content.length > 0 ? 1 : 0 };
    return { steps: [STORY[0]!, ...BUILD], at: content.length > 0 ? 1 + build : 0 };
  }
  return { steps: BUILD, at: build };
}

/** How long this kind of work usually takes, so nobody wonders whether it hangs. */
function usual(run: RunInfo, deck: Deck | undefined, straight: boolean): string | null {
  if (run.workflow === 'new-deck' && !straight) return deck?.kind === 'deep' ? null : 'usually 1 to 3 minutes';
  if (run.workflow !== 'build-deck' && run.workflow !== 'new-deck') return null;
  return deck?.kind === 'deep' ? 'a deep deck takes a while' : deck?.kind === 'compile' ? 'usually 3 to 6 minutes' : deck?.kind === 'slide' ? null : 'usually 5 to 12 minutes';
}

/** A run on a deck: what it is doing, how long it has been at it, and the slides as they appear. */
export function Progress({ run, onOpen }: { run: RunInfo; onOpen?: (id: string) => void }) {
  const id = String(run.inputs?.deck ?? '');
  const entry = useDecks().decks.find((deck) => deck.id === id) ?? null;
  const deck = useDeck(entry).data;
  const brief = useJsonFile<{ straight?: boolean }>(entry && !entry.sample ? `decks/${id}/brief.json` : null).data;
  const at = `decks/${id}/doing.json`;
  const doing = useJsonFile<{ text?: string; at?: string }>((useFiles(at).data?.length ?? 0) > 0 ? at : null).data;
  const now = useNow(true);
  const [stopping, setStopping] = useState(false);
  const { steps, at: step } = where(run, deck, brief?.straight === true);
  const title = run.workflow === 'new-deck' && brief?.straight === true ? (deck?.kind === 'slide' ? 'Making the slide' : 'Making the deck') : (TITLES[run.workflow ?? ''] ?? 'Working');
  const small = run.workflow === 'change-slide' || run.workflow === 'change-deck' || run.workflow === 'fill-gaps';
  const fresh = doing?.text && doing.at && Number(new Date(doing.at)) > run.startedAt ? doing.text : null;
  const read = fresh?.startsWith('Reading') ? fresh : null;
  // Reading takes seconds. After that it is thinking and writing, until the first slides come in.
  const reading = read && now - Number(new Date(doing!.at!)) < 25_000 ? read : read && !small && steps[step]!.id === 'data' ? 'Working out the answer and writing the first slides' : null;
  const slides = (deck?.slides ?? []).filter((slide) => slide.picture);
  const face = deck ? faceOf(deck) : undefined;
  const long = usual(run, deck, brief?.straight === true);
  const asked = String(run.inputs?.request ?? '');
  return (
    <section aria-label={title} className="flex flex-col gap-4 rounded-md border border-border p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex flex-wrap items-baseline gap-2">
            <span className="text-title-sm">{title}</span>
            <span className="text-caption tabular-nums text-fg-secondary">{`${formatDuration(now - run.startedAt)}${long ? `, ${long}` : ''}`}</span>
          </p>
          <p className="mt-1 truncate text-body text-fg-secondary" title={deck?.title}>{asked ? `“${asked}”` : (deck?.title ?? '')}</p>
        </div>
        <div className="flex shrink-0 gap-2">
          {onOpen && slides.length > 0 && <Button size="sm" onClick={() => onOpen(id)}>Open</Button>}
          <Button size="sm" variant="ghost" disabled={stopping} onClick={() => { setStopping(true); stopRun({ runId: run.id }).catch(() => setStopping(false)); }}>
            {stopping ? 'Stopping…' : 'Stop'}
          </Button>
        </div>
      </div>
      <p className="flex items-center gap-2 text-body"><Spinner /> <span className="min-w-0 truncate">{run.status === 'waiting' ? 'Waiting for you: see Approvals above' : (reading ?? (small ? 'Working on it' : steps[step]!.now))}</span></p>
      {!small && (
        <ol className="flex gap-1.5">
          {steps.map((item, i) => (
            <li key={item.id} className="min-w-0 flex-1" aria-current={i === step ? 'step' : undefined}>
              <div aria-hidden className="rounded-full" style={{ height: 4, background: i > step ? 'var(--bg-emphasis)' : i === step ? 'var(--status-running)' : 'var(--fg)' }} />
              <span className={`mt-2 flex items-center gap-1 text-caption ${i > step ? 'text-fg-tertiary' : 'text-fg'}`}>
                {i < step && <CheckIcon size={14} />}
                <span className="truncate">{item.title}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
      {entry && face && slides.length > 1 && !small && (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(112px, 1fr))' }} aria-hidden>
          {slides.slice(0, 16).map((slide) => (
            <img key={slide.id} src={pictureOf(entry, slide) ?? ''} alt="" className="block w-full rounded-xs border border-border transition-opacity duration-240" style={{ opacity: slide.status === 'ghost' ? 0.45 : 1 }} />
          ))}
        </div>
      )}
    </section>
  );
}
