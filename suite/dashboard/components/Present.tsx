import { useEffect } from 'react';
import { pictureOf, type Deck, type Entry } from '../lib/decks';

/** The slides alone, over everything: arrows and clicks move, Escape ends. */
export function Present({ deck, entry, page, onPage, onClose }: { deck: Deck; entry: Entry; page: number; onPage: (page: number) => void; onClose: () => void }) {
  const last = deck.slides.length;
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const by = ['ArrowRight', 'ArrowDown', 'PageDown', ' '].includes(event.key) ? 1 : ['ArrowLeft', 'ArrowUp', 'PageUp'].includes(event.key) ? -1 : 0;
      if (event.key === 'Escape' || by) {
        event.preventDefault();
        event.stopPropagation();
      }
      if (event.key === 'Escape') onClose();
      if (by) onPage(Math.min(last, Math.max(1, page + by)));
    };
    window.addEventListener('keydown', key, true);
    return () => window.removeEventListener('keydown', key, true);
  }, [page, last, onPage, onClose]);
  const slide = deck.slides[page - 1];
  return (
    <div role="dialog" aria-label="Presenting" aria-modal="true" onClick={() => (page < last ? onPage(page + 1) : onClose())} className="flex cursor-pointer items-center justify-center" style={{ position: 'fixed', inset: 0, zIndex: 100, background: '#000' }}>
      <img src={pictureOf(entry, slide) ?? ''} alt={slide?.title ?? ''} style={{ maxWidth: '100%', maxHeight: '100%', aspectRatio: '16 / 9', width: '100%', objectFit: 'contain' }} />
      <span className="absolute text-caption tabular-nums" style={{ bottom: 12, right: 16, color: '#9a9a9a' }}>{`${page} of ${last}. Esc ends.`}</span>
    </div>
  );
}
