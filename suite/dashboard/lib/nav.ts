import { createContext, useContext } from 'react';

export type Tab = 'storyline' | 'slides' | 'sources';

/** The page a deck is on: `deck:` and its folder's name. */
export const pageOf = (deck: string) => `deck:${deck}`;

/** Where the person is: a page of the sidebar, and in a deck which part of it. */
export type Nav = {
  /** 'decks', 'new', 'settings' or a deck's page. */
  page: string;
  /** Null until the deck is read: then it opens on the part that fits where it stands. */
  tab: Tab | null;
  slide: string | null;
  go: (page: string) => void;
  /** Opens a deck, on a part of it or on the one that fits. */
  open: (deck: string, tab?: Tab) => void;
  show: (tab: Tab, slide?: string) => void;
  pick: (slide: string) => void;
};
export const NavContext = createContext<Nav | null>(null);
export function useNav(): Nav {
  const nav = useContext(NavContext);
  if (!nav) throw new Error('useNav() works inside the app.');
  return nav;
}
