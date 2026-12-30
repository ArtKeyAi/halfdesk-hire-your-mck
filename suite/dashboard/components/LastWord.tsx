import { Button, CheckIcon, formatAgo, Notice, useNow, useRuns, XIcon } from '@halfdesk/dashboard';
import { useState } from 'react';
import { useDeckRuns, WORK } from '../lib/decks';

const HOUR = 3_600_000;
const closed = new Set<string>(); // kept while the app is open, so a closed note stays closed on the other pages

/** What the last run on this deck did, in its own words, or why it ended early. Shown for an hour, or until it is closed. */
export function LastWord({ deck }: { deck: string }) {
  const [, again] = useState(0);
  const now = useNow(true);
  const going = useDeckRuns(deck).length > 0;
  const run = (useRuns().data ?? []).find((item) => item.kind === 'suite' && WORK.has(item.workflow ?? '') && item.inputs?.deck === deck);
  if (going || !run?.endedAt || now - run.endedAt > HOUR || closed.has(run.id)) return null;
  const said = run.steps.map((step) => step.summary).filter(Boolean).at(-1);
  if (run.status === 'failed') return <Notice tone="failed">{`This stopped before it was done. ${run.error ?? run.steps.find((step) => step.error)?.error ?? 'Start it again to go on from here.'}`}</Notice>;
  if (run.status !== 'completed' || !said) return null;
  return (
    <div role="status" className="flex items-start gap-3 rounded-md border border-border bg-bg-subtle py-2 pr-2 pl-4">
      <span aria-hidden className="inline-flex shrink-0 items-center" style={{ height: 28, color: 'var(--status-running)' }}><CheckIcon size={16} /></span>
      <p className="min-w-0 flex-1 py-1 text-body text-pretty">{said.replace(/([^.!?])$/, '$1.')} <span className="text-fg-tertiary">{formatAgo(run.endedAt)}</span></p>
      <Button size="sm" variant="ghost" aria-label="Close this note" onClick={() => { closed.add(run.id); again((n) => n + 1); }}><XIcon /></Button>
    </div>
  );
}
