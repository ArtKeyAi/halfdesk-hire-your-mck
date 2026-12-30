import { ClipboardCheckIcon, FileTextIcon, LayersIcon } from '@halfdesk/dashboard';
import type { ReactNode } from 'react';
import { useNav, type Tab } from '../lib/nav';

const TABS: { id: Tab; title: string; icon: ReactNode }[] = [
  { id: 'storyline', title: 'Storyline', icon: <FileTextIcon size={16} /> },
  { id: 'slides', title: 'Slides', icon: <LayersIcon size={16} /> },
  { id: 'sources', title: 'Sources', icon: <ClipboardCheckIcon size={16} /> },
];

/** The three parts of the deck that is open. */
export function DeckTabs() {
  const { tab, show } = useNav();
  return (
    <nav aria-label="This deck" className="flex gap-1 border-b border-border" style={{ marginTop: -8 }}>
      {TABS.map((item) => {
        const on = item.id === tab;
        return (
          <button key={item.id} type="button" aria-current={on ? 'page' : undefined} onClick={() => !on && show(item.id)} className={`flex items-center gap-2 px-3 py-2 text-body transition-colors duration-120 ${on ? 'font-medium text-fg' : 'text-fg-secondary hover:text-fg'}`} style={{ marginBottom: -1, borderBottom: `2px solid ${on ? 'var(--fg)' : 'transparent'}` }}>
            {item.icon} {item.title}
          </button>
        );
      })}
    </nav>
  );
}
