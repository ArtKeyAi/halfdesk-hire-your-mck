import { Button, EmptyState, LayersIcon, Notice, Page, Select, SelectContent, SelectItem, SelectTrigger, SelectValue, Skeleton, usePages } from '@halfdesk/dashboard';
import type { ReactNode } from 'react';
import { useDeck, useDecks, type Deck, type Entry } from '../lib/decks';

function Name({ entry }: { entry: Entry }) {
  const deck = useDeck(entry).data;
  return <>{deck?.title ?? entry.id}</>;
}

/** The deck a page is about, as a quiet control in its header. */
export function DeckPicker({ entry, decks, onChoose }: { entry: Entry; decks: Entry[]; onChoose: (id: string) => void }) {
  if (decks.length < 2) return null;
  return (
    <Select value={entry.id} onValueChange={onChoose}>
      <SelectTrigger aria-label="Deck" style={{ width: 240 }}>
        <SelectValue />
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
  const { data, error: broken } = useDeck(entry);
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
