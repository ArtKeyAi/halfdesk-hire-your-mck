import { HomeIcon, LayersIcon, Pages, PenIcon, RunPanel, SettingsIcon, StatusDot, useApprovals } from '@halfdesk/dashboard';
import { useMemo, useState } from 'react';
import { useDeck, useDecks, type Kind } from './lib/decks';
import { NavContext, type Nav, type Tab } from './lib/nav';
import { DeckPage } from './pages/Deck';
import { Decks } from './pages/Decks';
import { NewDeck } from './pages/NewDeck';
import { Settings } from './pages/Settings';

export default function App() {
  const [at, setAt] = useState<{ deck: string | null; tab: Tab; slide: string | null }>({ deck: null, tab: 'slides', slide: null });
  const [kind, setKind] = useState<Kind>('full');
  const waiting = (useApprovals().data?.length ?? 0) > 0;
  const entry = useDecks().decks.find((deck) => deck.id === at.deck) ?? null;
  const title = useDeck(entry).data?.title;
  const nav = useMemo<Nav>(
    () => ({
      ...at,
      open: (deck, tab) => setAt((now) => ({ deck, tab, slide: now.deck === deck ? now.slide : null })),
      show: (tab, slide) => {
        setAt((now) => ({ ...now, tab, slide: slide ?? now.slide }));
        window.scrollTo({ top: 0 });
      },
      pick: (slide) => setAt((now) => ({ ...now, slide })),
    }),
    [at],
  );
  return (
    <NavContext.Provider value={nav}>
      <Pages
        layout="sidebar"
        header={{ title: 'Hire your McK' }}
        pages={[
          { id: 'decks', title: 'Decks', icon: <HomeIcon />, content: <Decks onKind={setKind} />, badge: waiting ? <StatusDot tone="waiting" /> : undefined },
          { id: 'new', title: 'New deck', icon: <PenIcon />, content: <NewDeck kind={kind} onKind={setKind} /> },
          // The deck someone opened, by its name, until they open another.
          { id: 'deck', title: title ?? 'Deck', icon: <LayersIcon />, hidden: !entry, content: entry ? <DeckPage key={entry.id} entry={entry} /> : null },
          { id: 'settings', title: 'Settings', icon: <SettingsIcon />, group: 'secondary', content: <Settings /> },
        ]}
      />
      <RunPanel labels={{ 'deck-build': 'Checking and drawing the slides', 'deck-read': 'Reading sources', prepare: 'Getting the slide tools ready' }} />
    </NavContext.Provider>
  );
}
