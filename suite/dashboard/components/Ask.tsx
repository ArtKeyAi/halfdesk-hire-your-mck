import { LoadingButton, Notice, startRun, Textarea } from '@halfdesk/dashboard';
import { useState } from 'react';
import { act, say, useDeckRuns } from '../lib/decks';

/** A change in the person's own words: a line on what it covers, a few ideas, and one button. */
export function Ask({ deck, slide, workflow, label, placeholder, ideas, button, hint }: { deck: string; slide?: string; workflow: 'change-slide' | 'change-deck'; label: string; placeholder: string; ideas: string[]; button: string; hint: string }) {
  const [request, setRequest] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const going = useDeckRuns(deck).length > 0;
  const asked = request.trim();
  const id = `ask-${workflow}`;
  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      await act('deck-keep', { deck }).catch(() => undefined);
      await startRun({ workflow, inputs: { deck, request: asked, ...(slide ? { slide } : {}) } });
      setRequest('');
    } catch (e) {
      setError(say(e));
    }
    setBusy(false);
  };
  return (
    <div className="flex flex-col gap-3">
      <label htmlFor={id} className="text-label">{label}</label>
      <Textarea id={id} rows={3} value={request} onChange={(event) => setRequest(event.target.value)} placeholder={placeholder} />
      <div className="flex flex-wrap gap-2">
        {ideas.map((idea) => (
          <button key={idea} type="button" onClick={() => setRequest(asked ? `${asked.replace(/[.,;]$/, '')}. ${idea}` : idea)} className="rounded-full border border-border-strong px-3 py-1 text-label hover:bg-bg-muted transition-colors duration-120">
            {idea}
          </button>
        ))}
      </div>
      {error && <Notice tone="failed">{error}</Notice>}
      <div className="flex flex-wrap items-center gap-3">
        <LoadingButton loading={busy} disabled={!asked || going} onClick={() => void start()}>{button}</LoadingButton>
        <span className="text-caption text-fg-secondary">{going ? 'This deck is being worked on. You can ask for the next change when that ends.' : hint}</span>
      </div>
    </div>
  );
}
