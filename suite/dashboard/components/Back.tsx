import { Button, Notice } from '@halfdesk/dashboard';
import { useState } from 'react';
import { act, say, useDeckRuns, type Deck, type Entry } from '../lib/decks';

/** Takes the last change to a deck back, and puts it back again. Nothing shows until there is one. */
export function Back({ deck, entry }: { deck: Deck; entry: Entry }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const going = useDeckRuns(entry.id).length > 0;
  if (!deck.undo || going) return null;
  const go = () => {
    setBusy(true);
    setError(null);
    act('deck-back', { deck: entry.id })
      .catch((e: unknown) => setError(say(e)))
      .finally(() => setBusy(false));
  };
  return (
    <>
      <Button variant="ghost" disabled={busy} onClick={go}>{busy ? 'One moment…' : deck.undo === 'forward' ? 'Bring the change back' : 'Take back the last change'}</Button>
      {error && <Notice tone="failed">{error}</Notice>}
    </>
  );
}
