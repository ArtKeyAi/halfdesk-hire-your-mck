import { Button, ChevronLeftIcon, Notice, Page, Skeleton } from '@halfdesk/dashboard';
import { useEffect, useRef } from 'react';
import { useDeck, type Deck, type Entry } from '../lib/decks';
import { useNav } from '../lib/nav';
import { Slides } from './Slides';
import { Sources } from './Sources';
import { Storyline } from './Storyline';

/** One deck: the way back to all of them, and its three parts as tabs. */
export function DeckPage({ entry }: { entry: Entry }) {
  const { tab, go, show } = useNav();
  const { data: fresh, error } = useDeck(entry);
  // The first change to the sample moves it to decks/: the page keeps what it shows until the new file is read.
  const last = useRef<Deck | null>(null);
  if (fresh) last.current = fresh;
  const deck = fresh ?? last.current;
  const stage = deck?.stage;
  useEffect(() => {
    if (stage && !tab) show(['storyline', 'empty', 'questions'].includes(stage) ? 'storyline' : 'slides');
  }, [stage, tab]);
  return (
    <>
      <div className="mx-auto w-full px-6 pt-3" style={{ maxWidth: 1400, marginBottom: -12 }}>
        <span className="inline-flex" style={{ marginLeft: -8 }}>
          <Button size="sm" variant="ghost" onClick={() => go('decks')}><ChevronLeftIcon /> All decks</Button>
        </span>
      </div>
      {!deck || !tab ? (
        <Page>{error ? <Notice tone="failed">{error}</Notice> : <Skeleton className="h-64 w-full" />}</Page>
      ) : tab === 'slides' ? (
        <Slides deck={deck} entry={entry} />
      ) : tab === 'sources' ? (
        <Sources deck={deck} entry={entry} />
      ) : (
        <Storyline deck={deck} entry={entry} />
      )}
    </>
  );
}
