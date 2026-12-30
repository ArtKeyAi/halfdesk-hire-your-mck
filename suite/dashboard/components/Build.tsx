import { LoadingButton, startRun } from '@halfdesk/dashboard';
import { useState } from 'react';
import { finishing, say, useDeckRuns, type Deck, type Entry } from '../lib/decks';
import { useNav } from '../lib/nav';
import { hasUnsaved } from '../pages/Storyline';

/** A plan, or a deck that was stopped halfway: there is nothing to open, save or present yet. */
export const unbuilt = (deck: Deck): boolean => deck.stage === 'storyline' || deck.stage === 'part';

/** The one thing to do with a deck that isn't built. Nothing while it is being worked on. */
export function BuildButton({ deck, entry, onError }: { deck: Deck; entry: Entry; onError: (text: string | null) => void }) {
  const [starting, setStarting] = useState(false);
  const working = useDeckRuns(entry.id).length > 0;
  const { show } = useNav();
  if (working) return null;
  const build = async () => {
    if (hasUnsaved(deck, entry)) return show('storyline'); // the edits there go in first
    setStarting(true);
    onError(null);
    await startRun({ workflow: finishing(deck), inputs: { deck: entry.id } }).catch((e: unknown) => onError(say(e)));
    setStarting(false);
  };
  return <LoadingButton variant="primary" loading={starting} onClick={() => void build()}>{deck.stage === 'part' ? 'Finish the deck' : 'Build the deck'}</LoadingButton>;
}
