import { HomeIcon, PenIcon, Popover, PopoverContent, PopoverTrigger, SearchIcon, SearchInput, SettingsIcon, StatusDot, Tabs, TabsList, TabsTrigger, useApprovals } from '@halfdesk/dashboard';
import { useCallback, useEffect, useState, useSyncExternalStore, type ReactNode } from 'react';
import { useDeck, useDeckRuns, type Entry } from '../lib/decks';
import { pageOf, useNav } from '../lib/nav';
import { standing } from './DeckCard';

const WIDE = '(min-width: 1100px)';
const watch = (changed: () => void) => {
  const query = window.matchMedia(WIDE);
  query.addEventListener('change', changed);
  return () => query.removeEventListener('change', changed);
};

/** A page of the app: its icon and name, or only the icon in a small window. */
function Item({ page, title, icon, wide, badge }: { page: string; title: string; icon: ReactNode; wide: boolean; badge?: ReactNode }) {
  return (
    <TabsTrigger value={page} title={wide ? undefined : title} aria-label={wide ? undefined : title} className={wide ? 'w-full min-w-0 px-2' : 'w-full justify-center px-0'}>
      {icon}
      {wide && <span className="min-w-0 flex-1 truncate text-left">{title}</span>}
      {badge}
    </TabsTrigger>
  );
}

/** One deck by its name, with a dot while it is worked on or waits for the person. */
function DeckRow({ entry, onTitle, onPick }: { entry: Entry; onTitle: (id: string, title: string) => void; onPick?: () => void }) {
  const deck = useDeck(entry).data;
  const working = useDeckRuns(entry.id).length > 0;
  const title = deck?.title ?? entry.id;
  const state = deck ? standing(deck, working, entry.sample) : null;
  useEffect(() => onTitle(entry.id, title), [entry.id, title, onTitle]);
  return (
    <TabsTrigger value={pageOf(entry.id)} title={state ? `${title} (${state.word})` : title} onClick={onPick} className="w-full min-w-0 shrink-0 px-2">
      <span className="min-w-0 flex-1 truncate text-left font-normal">{title}</span>
      {state && (working || state.tone === 'waiting') && <StatusDot tone={state.tone} />}
    </TabsTrigger>
  );
}

/** Every deck, newest first, and a search over their names. */
function DeckList({ decks, onPick }: { decks: Entry[]; onPick?: () => void }) {
  const [query, setQuery] = useState('');
  const [titles, setTitles] = useState<Record<string, string>>({});
  const onTitle = useCallback((id: string, title: string) => setTitles((now) => (now[id] === title ? now : { ...now, [id]: title })), []);
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  // Its folder is named after what the person called it, which the title may no longer say.
  const found = decks.filter((entry) => {
    const name = `${titles[entry.id] ?? ''} ${entry.id.replace(/-/g, ' ')}`.toLowerCase();
    return words.every((word) => name.includes(word));
  });
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="shrink-0 p-2">
        <SearchInput value={query} onChange={setQuery} placeholder="Search decks" className="max-w-full" />
      </div>
      <TabsList aria-label="Decks" className="min-h-0 flex-1 flex-col items-stretch gap-0.5 overflow-y-auto px-2 pb-2">
        {found.map((entry) => <DeckRow key={entry.id} entry={entry} onTitle={onTitle} onPick={onPick} />)}
      </TabsList>
      {found.length === 0 && <p className="shrink-0 px-4 pb-4 text-caption text-pretty text-fg-secondary">{`No deck is called “${query.trim()}”.`}</p>}
    </div>
  );
}

/** The app's pages, then every deck. In a small window it folds to icons, and the decks open from the search icon. */
export function Sidebar({ decks, loading, page }: { decks: Entry[]; loading: boolean; page: string }) {
  const { go } = useNav();
  const wide = useSyncExternalStore(watch, () => window.matchMedia(WIDE).matches);
  const [finding, setFinding] = useState(false);
  const waiting = (useApprovals().data?.length ?? 0) > 0;
  const box = 'sticky top-0 flex h-screen shrink-0 flex-col border-r border-border bg-bg-subtle';
  const width = wide ? 248 : 48;
  // Tabs open where the person was before a reload, so they wait until the decks are known.
  if (loading) return <div className={box} style={{ width }} />;
  return (
    <Tabs aria-label="Hire your McK" value={page} onValueChange={go} orientation="vertical" activationMode="manual" className={box} style={{ width }}>
      {wide && <p className="shrink-0 truncate px-4 pt-4 pb-2 text-body font-medium text-fg">Hire your McK</p>}
      <TabsList aria-label="Pages" className="shrink-0 flex-col items-stretch gap-0.5 p-2">
        <Item page="decks" title="Decks" icon={<HomeIcon />} wide={wide} badge={waiting ? <StatusDot tone="waiting" /> : undefined} />
        <Item page="new" title="New deck" icon={<PenIcon />} wide={wide} />
      </TabsList>
      {wide ? (
        <div className="flex min-h-0 flex-1 flex-col border-t border-border">
          <DeckList decks={decks} />
        </div>
      ) : (
        <div className="flex-1 border-t border-border p-2">
          <Popover open={finding} onOpenChange={setFinding}>
            <PopoverTrigger asChild>
              <button type="button" aria-label="Find a deck" title="Find a deck" className={`flex h-8 w-full items-center justify-center rounded-sm hover:bg-bg-muted hover:text-fg ${page.startsWith('deck:') ? 'bg-bg-emphasis text-fg' : 'text-fg-secondary'}`}>
                <SearchIcon size={16} />
              </button>
            </PopoverTrigger>
            <PopoverContent side="right" align="start" className="flex flex-col" style={{ width: 280, maxHeight: 420 }}>
              <DeckList decks={decks} onPick={() => setFinding(false)} />
            </PopoverContent>
          </Popover>
        </div>
      )}
      <TabsList aria-label="More" className="shrink-0 flex-col items-stretch gap-0.5 border-t border-border p-2">
        <Item page="settings" title="Settings" icon={<SettingsIcon />} wide={wide} />
      </TabsList>
    </Tabs>
  );
}
