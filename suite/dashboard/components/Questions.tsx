import { Input, LoadingButton, Notice, startRun } from '@halfdesk/dashboard';
import { useState } from 'react';
import { act, say, useDeck, useDeckRuns, type Deck, type Entry } from '../lib/decks';
import { Chips } from './Choice';

/** What the brief leaves out and only the person knows, asked once, before anything is written. */
export function Questions({ deck, entry, name = false }: { deck: Deck; entry: Entry; name?: boolean }) {
  const [given, setGiven] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const going = useDeckRuns(entry.id).length > 0;
  const { questions } = deck;
  if (questions.length === 0 || going) return null;
  const needed = questions.findIndex((question, i) => !question.assume && !given[i]?.trim());
  const send = async () => {
    setBusy(true);
    setError(null);
    try {
      await act('deck-answer', { deck: entry.id, answers: JSON.stringify(questions.map((_, i) => given[i]?.trim() ?? '')) });
      await startRun({ workflow: 'new-deck', inputs: { deck: entry.id } });
    } catch (e) {
      setError(say(e));
      setBusy(false);
    }
  };
  return (
    <form
      aria-label={`Questions about ${deck.title}`}
      className="flex flex-col gap-6 rounded-md border border-border-strong p-5"
      onSubmit={(event) => {
        event.preventDefault();
        if (!busy && needed < 0) void send();
      }}
    >
      <div>
        <p className="text-title-sm">{`${questions.length === 1 ? 'One question' : `${questions.length} questions`} before it starts${name ? `: ${deck.title}` : ''}`}</p>
        <p className="mt-1 text-body text-pretty text-fg-secondary">Your brief doesn’t say this, and the answer depends on it.</p>
      </div>
      <ol className="flex flex-col gap-6">
        {questions.map((question, i) => {
          const id = `question-${entry.id}-${i}`;
          return (
            <li key={question.ask} className="flex items-start gap-3">
              <span aria-hidden className="shrink-0 text-body tabular-nums text-fg-tertiary" style={{ width: 16 }}>{i + 1}</span>
              <div className="flex min-w-0 flex-1 flex-col gap-2">
                <label htmlFor={id} className="text-body font-medium text-pretty">{question.ask}</label>
                {question.options.length > 0 && <Chips options={question.options} value={given[i] ?? ''} onPick={(option) => setGiven((now) => ({ ...now, [i]: now[i] === option ? '' : option }))} />}
                <Input id={id} value={given[i] ?? ''} onChange={(event) => setGiven((now) => ({ ...now, [i]: event.target.value }))} placeholder={question.options.length > 0 ? 'Pick one, or write your own' : 'Write it here'} maxLength={300} />
                {!question.assume && !given[i]?.trim() && <p className="text-caption text-fg-secondary">It needs your answer to this one.</p>}
                {question.assume && <p className="text-caption text-pretty text-fg-secondary">{`Left empty, it assumes: ${question.assume}`}</p>}
              </div>
            </li>
          );
        })}
      </ol>
      {error && <Notice tone="failed">{error}</Notice>}
      <div className="flex flex-wrap items-center gap-3">
        <LoadingButton type="submit" variant="primary" loading={busy} disabled={needed >= 0}>{deck.kind === 'slide' ? 'Make the slide' : 'Write the storyline'}</LoadingButton>
        {needed >= 0 && <span className="text-caption text-fg-secondary">{`Answer question ${needed + 1} first.`}</span>}
      </div>
    </form>
  );
}

/** The same, on the Decks page: nothing until this deck has questions. */
export function Asking({ entry }: { entry: Entry }) {
  const deck = useDeck(entry).data;
  return deck ? <Questions deck={deck} entry={entry} name /> : null;
}
