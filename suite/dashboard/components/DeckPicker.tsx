import { Button, EmptyState, LayersIcon, Notice, Page, Select, SelectContent, SelectItem, SelectTrigger, SelectValue, Skeleton, usePages } from '@halfdesk/dashboard';
import { useRef, type ReactNode } from 'react';
import { useDeck, useDecks, type Deck, type Entry } from '../lib/decks';

function Name({ entry }: { entry: Entry }) {
  const deck = useDeck(entry).data;
  return <>{deck?.title ?? entry.id}</>;
}

/** A page's title that is also the choice of deck. With one deck, just its name. */
export function DeckPicker({ title, entry, decks, onChoose }: { title: string; entry: Entry; decks: Entry[]; onChoose: (id: string) => void }) {
  if (decks.length < 2) return <>{title}</>;
  return (
    <Select value={entry.id} onValueChange={onChoose}>
      <SelectTrigger aria-label="Deck" className="text-title font-semibold" style={{ border: 'none', padding: 0, height: 28, width: 'auto', maxWidth: '100%', gap: 8, background: 'none' }}>
        <SelectValue>{title}</SelectValue>
      </SelectTrigger>
      <SelectContent>
        {decks.map((deck) => (
          <SelectItem key={deck.id} value={deck.id}>
            <Name entry={deck} />
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** Finds the chosen deck (else the newest) and says so plainly while there is none. */
export function WithDeck({ title, chosen, children }: { title: string; chosen: string | null; children: (deck: Deck, entry: Entry, decks: Entry[]) => ReactNode }) {
  const { decks, loading, error } = useDecks();
  const pages = usePages();
  const entry = decks.find((deck) => deck.id === chosen) ?? decks[0] ?? null;
  const { data: fresh, error: broken } = useDeck(entry);
  // The first change to the sample moves it to decks/: the page keeps what it shows until the new file is read.
  const last = useRef<{ id: string; deck: Deck } | null>(null);
  if (entry && fresh) last.current = { id: entry.id, deck: fresh };
  const data = fresh ?? (last.current && last.current.id === entry?.id ? last.current.deck : undefined);
  if (error) return <Page title={title}><Notice tone="failed">{error}</Notice></Page>;
  if (loading) return <Page title={title}><Skeleton className="h-64 w-full" /></Page>;
  if (!entry)
    return (
      <Page title={title}>
        <EmptyState icon={LayersIcon} title="No deck yet" action={<Button variant="primary" onClick={() => pages.go('new')}>New deck</Button>}>
          Say what has to be decided, and the storyline shows up here.
        </EmptyState>
      </Page>
    );
  if (broken) return <Page title={title}><Notice tone="failed">{broken}</Notice></Page>;
  if (!data) return <Page title={title}><Skeleton className="h-64 w-full" /></Page>;
  return <>{children(data, entry, decks)}</>;
}
