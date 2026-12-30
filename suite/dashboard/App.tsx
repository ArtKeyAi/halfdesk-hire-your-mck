import { ErrorBoundary, RunPanel } from '@halfdesk/dashboard';
import { useMemo, useState } from 'react';
import { Sidebar } from './components/Sidebar';
import { useDecks, type Kind } from './lib/decks';
import { NavContext, pageOf, type Nav, type Tab } from './lib/nav';
import { DeckPage } from './pages/Deck';
import { Decks } from './pages/Decks';
import { NewDeck } from './pages/NewDeck';
import { Settings } from './pages/Settings';

export default function App() {
  const [at, setAt] = useState<{ page: string; tab: Tab | null; slide: string | null }>({ page: 'decks', tab: null, slide: null });
  const [kind, setKind] = useState<Kind>('full');
  const { decks, loading } = useDecks();
  const nav = useMemo<Nav>(() => {
    const top = () => window.scrollTo({ top: 0 });
    const go = (page: string, tab: Tab | null = null) => {
      setAt((now) => (now.page === page ? { ...now, tab: tab ?? now.tab } : { page, tab, slide: null }));
      top();
    };
    return {
      ...at,
      go: (page) => go(page),
      open: (deck, tab) => go(pageOf(deck), tab ?? null),
      show: (tab, slide) => {
        setAt((now) => ({ ...now, tab, slide: slide ?? now.slide }));
        top();
      },
      pick: (slide) => setAt((now) => ({ ...now, slide })),
    };
  }, [at]);
  const entry = decks.find((deck) => pageOf(deck.id) === at.page) ?? null;
  // A deck that was removed is no page any more.
  const page = entry || at.page === 'new' || at.page === 'settings' ? at.page : 'decks';
  return (
    <NavContext.Provider value={nav}>
      <div className="flex min-h-screen">
        <Sidebar decks={decks} loading={loading} page={page} />
        {/* The run panel says how much room it takes, so it never covers the end of a page. */}
        <main className="min-w-0 flex-1" style={{ paddingBottom: 'var(--run-panel-space, 0px)' }}>
          <ErrorBoundary key={page} title="This page stopped working">
            {entry ? <DeckPage entry={entry} /> : page === 'new' ? <NewDeck kind={kind} onKind={setKind} /> : page === 'settings' ? <Settings /> : <Decks onKind={setKind} />}
          </ErrorBoundary>
        </main>
      </div>
      <RunPanel labels={{ 'deck-build': 'Checking and drawing the slides', 'deck-read': 'Reading sources', prepare: 'Getting the slide tools ready' }} />
    </NavContext.Provider>
  );
}
