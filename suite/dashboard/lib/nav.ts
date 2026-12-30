import { createContext, useContext } from 'react';

export type Tab = 'storyline' | 'slides' | 'sources';

/** The deck that is open, and which part of it shows. */
export type Nav = {
  deck: string | null;
  tab: Tab;
  slide: string | null;
  /** Opens a deck on its own page. Call `usePages().go('deck')` with it. */
  open: (deck: string, tab: Tab) => void;
  show: (tab: Tab, slide?: string) => void;
  pick: (slide: string) => void;
};
export const NavContext = createContext<Nav | null>(null);
export function useNav(): Nav {
  const nav = useContext(NavContext);
  if (!nav) throw new Error('useNav() works inside the app.');
  return nav;
}
