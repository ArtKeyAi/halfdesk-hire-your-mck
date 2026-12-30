import { Button, Dialog, DialogContent, DialogDescription, DialogTitle, formatAgo, LoadingButton, Notice, plural, Skeleton, StatusDot, XIcon } from '@halfdesk/dashboard';
import { useState } from 'react';
import { act, faceOf, pictureOf, say, useDeck, useDeckRuns, type Deck, type Entry } from '../lib/decks';

/** Where a deck stands, in a few words. */
export function standing(deck: Deck, working: boolean, sample: boolean): { tone: 'running' | 'waiting' | 'idle'; word: string } {
  if (working) return { tone: 'running', word: 'Working on it' };
  if (sample) return { tone: 'idle', word: 'Sample' };
  if (deck.stage === 'empty') return { tone: 'idle', word: 'Not started' };
  if (deck.stage === 'questions') return { tone: 'waiting', word: deck.questions.length === 1 ? 'Asks you one thing' : `Asks you ${deck.questions.length} things` };
  if (deck.stage === 'storyline') return { tone: 'waiting', word: 'Read the storyline' };
  if (deck.stage === 'part') return { tone: 'waiting', word: 'Not finished' };
  if (deck.kind !== 'storyline' && deck.counts.gaps > 0) return { tone: 'waiting', word: deck.counts.gaps === 1 ? '1 number open' : `${deck.counts.gaps} numbers open` };
  return { tone: 'running', word: 'Ready' };
}

/** What a deck holds, on one line. */
export function facts(deck: Deck): string {
  const { numbers, gaps, estimates } = deck.counts;
  const slides = plural(deck.counts.slides, 'slide', 'slides');
  if (!deck.counts.slides) return 'The brief is saved';
  if (deck.stage === 'storyline' || deck.kind === 'storyline') return `${slides}, storyline only`;
  return `${slides}, ${plural(numbers, 'number', 'numbers')}${estimates > 0 ? estimates === 1 ? ', 1 an estimate' : `, ${estimates} of them estimates` : numbers > 0 && gaps === 0 ? ', all traced' : ''}`;
}

export function DeckCard({ entry, onOpen }: { entry: Entry; onOpen: () => void }) {
  const { data: deck, error } = useDeck(entry);
  const working = useDeckRuns(entry.id).length > 0;
  const [removing, setRemoving] = useState(false);
  if (error) return <Notice tone="failed">{error}</Notice>;
  if (!deck) return <Skeleton className="h-64 w-full" />;
  const face = pictureOf(entry, faceOf(deck));
  const state = standing(deck, working, entry.sample);
  return (
    <div className="relative flex min-w-0 flex-col">
      <button type="button" onClick={onOpen} className="flex w-full min-w-0 flex-1 flex-col overflow-hidden rounded-md border border-border text-left hover:bg-bg-subtle transition-colors duration-120">
        <span className="block w-full border-b border-border" style={{ aspectRatio: '16 / 9', background: '#fff' }}>
          {face ? (
            <img src={face} alt="" className="block h-full w-full object-cover" />
          ) : (
            <span className="flex h-full w-full flex-col justify-center gap-2 px-8" aria-hidden>
              <span className="block rounded-xs" style={{ width: '62%', height: 9, background: '#d9dde1' }} />
              <span className="block rounded-xs" style={{ width: '40%', height: 9, background: '#e8ebee' }} />
            </span>
          )}
        </span>
        <span className="flex w-full flex-1 flex-col gap-1 p-4">
          <span className="line-clamp-2 text-title-sm" title={deck.title}>{deck.title}</span>
          <span className="truncate text-body text-fg-secondary">{facts(deck)}</span>
          <span className="flex items-center justify-between gap-3 text-caption text-fg-secondary" style={{ marginTop: 'auto', paddingTop: 4 }}>
            <span className="inline-flex items-center gap-1.5">
              <StatusDot tone={state.tone} /> {state.word}
            </span>
            {!entry.sample && <span className="shrink-0 text-fg-tertiary" style={{ paddingRight: working ? 0 : 32 }}>{formatAgo(entry.modifiedAt)}</span>}
          </span>
        </span>
      </button>
      {!entry.sample && !working && (
        <span className="absolute" style={{ bottom: 11, right: 10 }}>
          <Button size="sm" variant="ghost" aria-label={`Remove ${deck.title}`} title="Remove" onClick={() => setRemoving(true)}>
            <XIcon />
          </Button>
        </span>
      )}
      {removing && <Remove entry={entry} title={deck.title} onClose={() => setRemoving(false)} />}
    </div>
  );
}

function Remove({ entry, title, onClose }: { entry: Entry; title: string; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const go = () => {
    setBusy(true);
    act('deck-remove', { deck: entry.id })
      .then(onClose)
      .catch((e: unknown) => {
        setError(say(e));
        setBusy(false);
      });
  };
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="flex flex-col gap-3 p-6" style={{ maxWidth: 460 }}>
        <DialogTitle>Remove this deck?</DialogTitle>
        <DialogDescription>{`“${title}” moves to the trash folder of this suite, with its PowerPoint and Excel files. Nothing is deleted.`}</DialogDescription>
        {error && <Notice tone="failed">{error}</Notice>}
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="ghost" onClick={onClose}>Keep it</Button>
          <LoadingButton loading={busy} onClick={go}>Remove deck</LoadingButton>
        </div>
      </DialogContent>
    </Dialog>
  );
}
