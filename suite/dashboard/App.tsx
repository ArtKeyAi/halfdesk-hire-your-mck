import { ClipboardCheckIcon, FileTextIcon, HomeIcon, LayersIcon, Pages, PenIcon, RunPanel, SettingsIcon, StatusDot, useApprovals } from '@halfdesk/dashboard';
import { useState } from 'react';
import type { Kind } from './lib/decks';
import { Decks } from './pages/Decks';
import { NewDeck } from './pages/NewDeck';
import { Settings } from './pages/Settings';
import { Slides } from './pages/Slides';
import { Sources } from './pages/Sources';
import { Storyline } from './pages/Storyline';

export default function App() {
  const [deck, setDeck] = useState<string | null>(null);
  const [slide, setSlide] = useState<string | null>(null);
  const [kind, setKind] = useState<Kind>('full');
  const waiting = (useApprovals().data?.length ?? 0) > 0;
  const choose = (id: string) => {
    setDeck(id);
    setSlide(null);
  };
  return (
    <>
      <Pages
        layout="sidebar"
        header={{ title: 'Hire your McK' }}
        pages={[
          { id: 'decks', title: 'Decks', icon: <HomeIcon />, content: <Decks onChoose={choose} onKind={setKind} />, badge: waiting ? <StatusDot tone="waiting" /> : undefined },
          { id: 'new', title: 'New deck', icon: <PenIcon />, content: <NewDeck kind={kind} onKind={setKind} onStarted={choose} /> },
          { id: 'storyline', title: 'Storyline', icon: <FileTextIcon />, content: <Storyline chosen={deck} onChoose={choose} onSlide={setSlide} /> },
          { id: 'slides', title: 'Slides', icon: <LayersIcon />, content: <Slides chosen={deck} onChoose={choose} slide={slide} onSlide={setSlide} /> },
          { id: 'sources', title: 'Sources', icon: <ClipboardCheckIcon />, content: <Sources chosen={deck} onChoose={choose} onSlide={setSlide} /> },
          { id: 'settings', title: 'Settings', icon: <SettingsIcon />, group: 'secondary', content: <Settings /> },
        ]}
      />
      <RunPanel labels={{ 'deck-build': 'Checking and drawing the slides', 'deck-read': 'Reading sources', prepare: 'Getting the slide tools ready' }} />
    </>
  );
}
