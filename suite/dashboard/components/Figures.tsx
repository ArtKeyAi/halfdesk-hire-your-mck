import { OpenIcon, StatusDot } from '@halfdesk/dashboard';
import type { ReactNode } from 'react';
import { plain, type Figure } from '../lib/decks';

export const KIND: Record<Figure['kind'], string> = { web: 'Public source', yours: 'Your material', assumed: 'Assumed', calculated: 'Calculated', estimate: 'Estimate' };

/** How far a number can be trusted, in words: what was checked, never a promise. */
export function trust(figure: Figure): { tone: 'running' | 'waiting' | 'idle'; word: string; text: string } {
  if (figure.kind === 'estimate') return { tone: 'idle', word: 'Estimate', text: 'Worked out from other numbers and the assumptions below. The slide shows how.' };
  if (figure.kind === 'calculated') return { tone: 'idle', word: 'Calculated', text: 'Worked out from other numbers in this deck. The workbook holds the live formula.' };
  if (figure.kind === 'yours') return { tone: 'idle', word: 'From you', text: 'Taken from the material you gave. It isn’t checked against anything else.' };
  if (figure.kind === 'assumed') return { tone: 'waiting', word: 'Assumed', text: 'You didn’t give this number and no source has it: the deck set it itself. You can put in your own on the Sources tab.' };
  if (figure.checked === 'match') return { tone: 'running', word: 'Found on its page', text: 'The quoted words were looked up on the page again, and they are there.' };
  if (figure.checked === 'not_found') return { tone: 'waiting', word: 'Not found again', text: 'The page opens, but the quoted words aren’t on it. Check this one yourself.' };
  if (figure.checked === 'unreachable') return { tone: 'waiting', word: 'Page didn’t open', text: 'The page couldn’t be opened for the second check. Open it yourself before you rely on this number.' };
  return { tone: 'idle', word: 'Not checked again', text: 'Read once, when the deck was made.' };
}

/** The period to write after a number's name: none when the name already says it. */
export const named = (figure: Figure): string => (figure.period && !figure.label.toLowerCase().includes(figure.period.toLowerCase()) ? figure.period : '');

export const Outside = ({ url, children }: { url: string; children: ReactNode }) => (
  <a href={url} target="_blank" rel="noreferrer" className="inline-flex max-w-full items-center gap-1 underline" title={url}>
    <span className="truncate">{children}</span> <span className="shrink-0"><OpenIcon size={14} /></span>
  </a>
);

/** Everything behind one number, and behind the numbers it is worked out from. */
export function Behind({ figure, all }: { figure: Figure; all: Figure[] }) {
  const state = trust(figure);
  const inputs = (figure.inputs ?? []).flatMap((id) => all.filter((other) => other.id === id));
  return (
    <div className="flex flex-col gap-5 text-body">
      <div>
        <p className="text-display tabular-nums">{figure.text}</p>
        <p className="mt-1 text-pretty text-fg-secondary">{figure.label}{named(figure) ? `, ${named(figure)}` : ''}</p>
      </div>
      <p className="flex items-start gap-2"><span className="inline-flex shrink-0 items-center" style={{ height: 20 }}><StatusDot tone={state.tone} /></span><span className="text-pretty"><span className="font-medium">{state.word}.</span> <span className="text-fg-secondary">{state.text}</span></span></p>
      {figure.excerpt && (
        <blockquote className="rounded-md bg-bg-subtle p-4 text-pretty">
          {`“${figure.excerpt}”`}
          {figure.locator && <span className="mt-2 block text-caption text-fg-secondary">{figure.locator}</span>}
        </blockquote>
      )}
      {!figure.excerpt && figure.locator && <Part title={figure.kind === 'assumed' ? 'Why this number' : 'Where in it'}>{figure.kind === 'assumed' ? plain(figure.locator) : figure.locator}</Part>}
      {figure.formula && <Part title="How it’s worked out">{figure.formula}</Part>}
      {figure.assumptions && figure.assumptions.length > 0 && (
        <Part title="Assumes">
          <ul className="flex flex-col gap-1">{figure.assumptions.map((line) => <li key={line}>{line}</li>)}</ul>
        </Part>
      )}
      {inputs.length > 0 && (
        <Part title="Worked out from">
          <ul className="mt-1 flex flex-col gap-3">
            {inputs.map((input) => (
              <li key={input.id} className="min-w-0">
                <span className="font-medium text-fg">{input.text}</span> {input.label}{named(input) ? `, ${named(input)}` : ''}
                <span className="block min-w-0 text-caption">{input.url ? <Outside url={input.url}>{input.site ?? input.url}</Outside> : KIND[input.kind]}</span>
              </li>
            ))}
          </ul>
        </Part>
      )}
      {figure.source && figure.kind !== 'calculated' && figure.kind !== 'assumed' && (
        <Part title="Source">
          <span className="block">{figure.source}</span>
          <span className="block text-fg-secondary">{[figure.publisher, figure.published].filter(Boolean).join(', ')}</span>
          {figure.url && <span className="mt-1 block min-w-0"><Outside url={figure.url}>{figure.site ?? figure.url}</Outside></span>}
        </Part>
      )}
    </div>
  );
}

const Part = ({ title, children }: { title: string; children: ReactNode }) => (
  <div className="min-w-0">
    <p className="font-medium">{title}</p>
    <div className="mt-0.5 min-w-0 text-pretty text-fg-secondary">{children}</div>
  </div>
);
