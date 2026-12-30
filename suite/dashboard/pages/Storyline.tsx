import { Button, ChevronDownIcon, ChevronUpIcon, formatCount, Grid, LoadingButton, Notice, Page, Section, startRun, StatusDot, Textarea, UndoIcon, useJsonFile, XIcon } from '@halfdesk/dashboard';
import { useEffect, useState } from 'react';
import { Ask } from '../components/Ask';
import { Back } from '../components/Back';
import { DeckTabs } from '../components/DeckTabs';
import { LastWord } from '../components/LastWord';
import { Progress } from '../components/Progress';
import { Questions } from '../components/Questions';
import { act, finishing, pictureOf, say, useDeckRuns, type Deck, type Entry, type Slide } from '../lib/decks';
import { useNav } from '../lib/nav';

type Edits = { titles: Record<string, string>; summary: Record<string, string>; thought: string | null; remove: string[]; order: string[] | null };
const CLEAN: Edits = { titles: {}, summary: {}, thought: null, remove: [], order: null };
/** Edits not saved yet, by deck and version, so a look at the slides doesn't lose them. */
const unsaved = new Map<string, Edits>();
export const hasUnsaved = (deck: Deck, entry: Entry) => { const edits = unsaved.get(`${entry.id} ${deck.built ?? ''}`); return edits !== undefined && JSON.stringify(edits) !== JSON.stringify(CLEAN); };
const words = (text: string) => text.trim().split(/\s+/).filter(Boolean).length;

export function Storyline({ deck, entry }: { deck: Deck; entry: Entry }) {
  const version = `${entry.id} ${deck.built ?? ''}`;
  const [edits, setEdits] = useState<Edits>(() => unsaved.get(version) ?? CLEAN);
  useEffect(() => void unsaved.set(version, edits), [version, edits]);
  const [looking, setLooking] = useState<string | null>(null);
  const [busy, setBusy] = useState<'save' | 'build' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState<string[]>([]);
  const runs = useDeckRuns(entry.id);
  const nav = useNav();
  const locked = runs.length > 0;
  const proof = deck.slides.filter((slide) => slide.role === 'content' || slide.role === 'backup');
  const order = edits.order ?? proof.map((slide) => slide.id);
  const rows = order.flatMap((id) => proof.filter((slide) => slide.id === id));
  const changed = Object.keys(edits.titles).length + Object.keys(edits.summary).length + edits.remove.length + (edits.thought !== null ? 1 : 0) + (edits.order ? 1 : 0);
  const shown = deck.slides.find((slide) => slide.id === looking) ?? proof[0];
  const put = (part: Partial<Edits>) => setEdits((now) => ({ ...now, ...part }));

  const save = async (): Promise<boolean> => {
    if (changed === 0) return true;
    setError(null);
    try {
      // Content slides trade places with one another; the pages around them stay where they are.
      let next = 0;
      const full = edits.order ? deck.slides.map((slide) => (proof.includes(slide) ? (order[next++] ?? slide.id) : slide.id)) : undefined;
      const { notes: said } = await act<{ notes?: string[] }>('deck-edit', { deck: entry.id, edits: JSON.stringify({ titles: edits.titles, summary: edits.summary, ...(edits.thought !== null ? { thought: edits.thought } : {}), remove: edits.remove, ...(full ? { order: full } : {}), label: 'Your edit' }) });
      setNotes(said ?? []);
      setEdits(CLEAN);
      return true;
    } catch (e) {
      setError(say(e));
      return false;
    }
  };
  const press = async (what: 'save' | 'build') => {
    setBusy(what);
    if ((await save()) && what === 'build') {
      try {
        await startRun({ workflow: finishing(deck), inputs: { deck: entry.id } });
        nav.go('decks');
      } catch (e) {
        setError(say(e));
      }
    }
    setBusy(null);
  };
  const move = (id: string, by: number) => {
    const from = order.indexOf(id);
    const next = [...order];
    next.splice(from, 1);
    next.splice(from + by, 0, id);
    put({ order: next });
  };
  const waiting = deck.stage === 'storyline' && deck.kind !== 'storyline';
  const canBuild = !entry.sample && !locked && (waiting || deck.stage === 'part' || deck.kind === 'storyline') && proof.length > 0;

  if (proof.length === 0)
    return (
      <Page title={deck.title} description="The storyline shows up here as soon as it’s written.">
        <DeckTabs />
        {runs.map((run) => <Progress key={run.id} run={run} />)}
        <Questions deck={deck} entry={entry} />
        {!locked && deck.questions.length === 0 && (
          <Notice tone="neutral">
            <span className="flex flex-wrap items-center gap-3">
              Your brief is saved, and nothing is written yet.
              <Button size="sm" onClick={() => void startRun({ workflow: 'new-deck', inputs: { deck: entry.id } }).catch((e: unknown) => setError(say(e)))}>{deck.kind === 'compile' ? 'Make the deck' : deck.kind === 'slide' ? 'Make the slide' : 'Write the storyline'}</Button>
            </span>
          </Notice>
        )}
        {error && <Notice tone="failed">{error}</Notice>}
      </Page>
    );
  return (
    <Page
      title={deck.title}
      description={waiting ? 'Read only the titles. If they make the case, build the deck. If not, this is the cheapest moment to change it.' : 'The argument, title by title. Edit any line: the slides are drawn again in a few seconds.'}
      actions={
        <>
          <Back deck={deck} entry={entry} />
          {canBuild && <LoadingButton variant="primary" loading={busy === 'build'} disabled={busy !== null} onClick={() => void press('build')}>{deck.stage === 'part' ? 'Finish the deck' : 'Build the deck'}</LoadingButton>}
        </>
      }
    >
      <DeckTabs />
      {runs.map((run) => <Progress key={run.id} run={run} />)}
      <LastWord deck={entry.id} />
      {error && <Notice tone="failed">{error}</Notice>}
      {notes.length > 0 && <Notice tone="neutral">{notes.join(' ')}</Notice>}
      <Grid columns="main-aside" gap={8}>
        <div className="flex min-w-0 flex-col gap-6">
          <div className="flex flex-col gap-1.5">
            <label htmlFor="thought" className="text-label">The answer</label>
            <Line id="thought" big value={edits.thought ?? deck.thought} locked={locked} onChange={(value) => put({ thought: value === deck.thought ? null : value })} />
          </div>
          <ol className="flex flex-col gap-6">
            {deck.summary.map((item, i) => {
              const sections = deck.sections.filter((section) => section.item === item.id).map((section) => section.id);
              const mine = rows.filter((slide) => slide.role === 'content' && (item.slides.includes(slide.id) || (slide.section !== undefined && sections.includes(slide.section))));
              return (
                <li key={item.id} className="flex flex-col gap-2 border-t border-border pt-4">
                  <div className="flex items-start gap-3">
                    <span className="shrink-0 pt-1.5 text-title-sm tabular-nums text-fg-tertiary" style={{ width: 20 }}>{i + 1}</span>
                    <div className="min-w-0 flex-1">
                      <Line id={`summary-${item.id}`} strong label={`Summary point ${i + 1}`} value={edits.summary[item.id] ?? item.text} locked={locked} onChange={(value) => put({ summary: without({ ...edits.summary, [item.id]: value }, item.id, value === item.text) })} />
                    </div>
                  </div>
                  <ul className="flex flex-col">
                    {mine.map((slide, k) => (
                      <Row
                        key={slide.id}
                        slide={slide}
                        value={edits.titles[slide.id] ?? slide.title}
                        gone={edits.remove.includes(slide.id)}
                        on={shown?.id === slide.id}
                        locked={locked}
                        first={k === 0}
                        last={k === mine.length - 1}
                        onLook={() => setLooking(slide.id)}
                        onChange={(value) => put({ titles: without({ ...edits.titles, [slide.id]: value }, slide.id, value === slide.title) })}
                        onMove={(by) => move(slide.id, by)}
                        onRemove={() => put({ remove: edits.remove.includes(slide.id) ? edits.remove.filter((id) => id !== slide.id) : [...edits.remove, slide.id] })}
                      />
                    ))}
                  </ul>
                </li>
              );
            })}
            {deck.summary.length === 0 && rows.map((slide) => (
              <Row key={slide.id} slide={slide} value={edits.titles[slide.id] ?? slide.title} gone={false} on locked={locked} first last onLook={() => setLooking(slide.id)} onChange={(value) => put({ titles: without({ ...edits.titles, [slide.id]: value }, slide.id, value === slide.title) })} />
            ))}
          </ol>
        </div>
        <aside className="min-w-0">
          <div className="sticky flex flex-col gap-3" style={{ top: 20 }}>
            {shown && pictureOf(entry, shown) && (
              <button
                type="button"
                aria-label={`Open slide ${shown.page}`}
                onClick={() => nav.show('slides', shown.id)}
                className="block w-full overflow-hidden rounded-md border border-border"
              >
                <img src={pictureOf(entry, shown) ?? ''} alt={`Slide ${shown.page}: ${shown.title}`} className="block w-full" />
              </button>
            )}
            {shown && (
              <div className="text-body text-fg-secondary">
                <p className="text-caption text-fg-tertiary">{`Page ${shown.page} · ${shown.name}`}</p>
                {shown.proves && <p className="mt-1 text-pretty"><span className="font-medium text-fg">Has to prove:</span> {shown.proves}</p>}
                <Needs deck={deck} slide={shown} />
              </div>
            )}
          </div>
        </aside>
      </Grid>
      {changed > 0 && (
        // Above the panel of runs, which sits in the same corner while something runs and for a minute after.
        <div className="sticky z-10 flex flex-wrap items-center justify-between gap-3 rounded-md border border-border-strong bg-bg px-4 py-3" style={{ bottom: 'calc(16px + var(--run-panel-space, 0px))' }}>
          <span className="text-body">{changed === 1 ? '1 edit' : `${formatCount(changed)} edits`}</span>
          <span className="flex gap-2">
            <Button variant="ghost" disabled={busy !== null} onClick={() => setEdits(CLEAN)}>Discard</Button>
            <LoadingButton loading={busy === 'save'} disabled={busy !== null || locked} onClick={() => void press('save')}>Save and redraw</LoadingButton>
          </span>
        </div>
      )}
      {deck.kept && <Differences deck={deck} />}
      {deck.audit && <Tested deck={deck} />}
      {!entry.sample && <Told deck={entry.id} />}
      <Section title="Change the story">
        <Ask
          deck={entry.id}
          workflow="change-deck"
          label="What should be different?"
          placeholder={waiting ? 'Start with the cost of waiting, and add a slide on what competitors did' : 'Make the case for the smaller option, and show what it saves'}
          ideas={['Lead with the money', 'Make it shorter', 'Add the strongest argument against us', 'Say it more plainly']}
          button="Change the story"
          hint={waiting ? 'Usually around a minute at this stage.' : 'Slides that don’t change stay as they are.'}
        />
      </Section>
    </Page>
  );
}

/** What the person answered before the storyline was written, and what was assumed where they didn't. */
function Told({ deck }: { deck: string }) {
  const answers = useJsonFile<{ answers?: { ask: string; answer?: string; assume?: string }[] }>(`decks/${deck}/brief.json`).data?.answers ?? [];
  if (answers.length === 0) return null;
  return (
    <Section title="What it goes by" description="Your answers. If one is wrong, say so below and the story changes with it.">
      <dl className="divide-y divide-border rounded-md border border-border">
        {answers.map((item) => (
          <div key={item.ask} className="px-4 py-3 text-body">
            <dt className="text-pretty text-fg-secondary">{item.ask}</dt>
            <dd className="mt-0.5 text-pretty">{item.answer ? item.answer : <><span className="font-medium">Assumed:</span> {item.assume ?? 'nothing'}</>}</dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}

function without(edits: Record<string, string>, id: string, same: boolean): Record<string, string> {
  if (!same) return edits;
  const { [id]: _, ...rest } = edits;
  return rest;
}

/** A line of text that looks like text until someone points at it, and grows with what is typed. */
function Line({ id, value, label, locked, big = false, strong = false, onChange }: { id: string; value: string; label?: string; locked: boolean; big?: boolean; strong?: boolean; onChange: (value: string) => void }) {
  return (
    <div className="grid">
      <span aria-hidden className={`${big ? 'text-title' : strong ? 'text-body font-semibold' : 'text-body'} whitespace-pre-wrap opacity-0`} style={{ gridArea: '1 / 1', padding: '5px 9px', wordBreak: 'break-word', pointerEvents: 'none' }}>{`${value} `}</span>
      <Textarea
        id={id}
        aria-label={label}
        rows={1}
        disabled={locked}
        value={value}
        onChange={(event) => onChange(event.target.value.replace(/\n/g, ' '))}
        className={`${big ? 'text-title' : strong ? 'text-body font-semibold' : 'text-body'}`}
        style={{ gridArea: '1 / 1', resize: 'none', overflow: 'hidden', minHeight: 0, height: '100%', padding: '4px 8px', borderColor: 'transparent', background: 'none', color: 'var(--fg)', opacity: 1 }}
      />
    </div>
  );
}

function Row({ slide, value, gone, on, locked, first, last, onLook, onChange, onMove, onRemove }: { slide: Slide; value: string; gone: boolean; on: boolean; locked: boolean; first: boolean; last: boolean; onLook: () => void; onChange: (value: string) => void; onMove?: (by: number) => void; onRemove?: () => void }) {
  const long = words(value) > 21;
  return (
    <li className="flex items-start gap-3 rounded-sm" onFocus={onLook} onMouseEnter={onLook} style={{ background: on ? 'var(--bg-subtle)' : undefined }}>
      <span className="shrink-0 pt-1.5 text-right text-body tabular-nums text-fg-tertiary" style={{ width: 20 }}>{slide.page}</span>
      <div className="min-w-0 flex-1" style={{ textDecoration: gone ? 'line-through' : undefined, opacity: gone ? 0.5 : 1 }}>
        <Line id={`title-${slide.id}`} label={`Title of slide ${slide.page}`} value={value} locked={locked || gone} onChange={onChange} />
        <p className="flex flex-wrap items-center gap-x-3 px-2 pt-0.5 pb-1.5 text-caption text-fg-tertiary">
          <span>{slide.name}</span>
          {slide.gaps > 0 && slide.status !== 'ghost' && <span className="inline-flex items-center gap-1.5"><StatusDot tone="waiting" /> {slide.gaps === 1 ? '1 number open' : `${slide.gaps} numbers open`}</span>}
          {long && <span className="inline-flex items-center gap-1.5"><StatusDot tone="waiting" /> {`${words(value)} words. 21 fit on two lines.`}</span>}
        </p>
      </div>
      {onRemove && onMove && !locked && (
        <span className="flex shrink-0 items-center pt-1" style={{ opacity: on ? 1 : 0 }}>
          <Button size="sm" variant="ghost" aria-label={`Move slide ${slide.page} up`} disabled={first} onClick={() => onMove(-1)}><ChevronUpIcon /></Button>
          <Button size="sm" variant="ghost" aria-label={`Move slide ${slide.page} down`} disabled={last} onClick={() => onMove(1)}><ChevronDownIcon /></Button>
          <Button size="sm" variant="ghost" aria-label={gone ? `Keep slide ${slide.page}` : `Remove slide ${slide.page}`} onClick={onRemove}>{gone ? <UndoIcon /> : <XIcon />}</Button>
        </span>
      )}
    </li>
  );
}

function Needs({ deck, slide }: { deck: Deck; slide: Slide }) {
  const needs = deck.gaps.filter((gap) => gap.slide === slide.id);
  if (needs.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="font-medium text-fg">Data it needs</p>
      <ul className="mt-1 flex flex-col gap-2">
        {needs.map((need) => (
          <li key={need.what} className="text-pretty">
            {need.what}
            {need.where && need.where.length > 0 && <span className="block text-caption text-fg-tertiary">{`Look in: ${need.where.join(', ')}`}</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

const on = (pages: number[]) => (pages.length === 0 ? '' : pages.length === 1 ? `Page ${pages[0]}` : `Pages ${pages.join(', ')}`);

/** A finished analysis on slides: every place where the deck says something else than it did, and what nobody could check. */
function Differences({ deck }: { deck: Deck }) {
  const { corrected, unproven } = deck.kept!;
  return (
    <Section title="Differences from your analysis" description={corrected.length === 0 ? 'No slips were found in it.' : 'What the deck corrects, and why.'}>
      {corrected.length > 0 && (
        <ul className="divide-y divide-border rounded-md border border-border">
          {corrected.map((item) => (
            <li key={`${item.where}${item.was}`} className="px-4 py-3 text-body">
              <p className="text-pretty">
                <span className="text-fg-secondary" style={{ textDecoration: 'line-through' }}>{item.was}</span> <span className="font-medium">{item.now}</span>
              </p>
              <p className="mt-0.5 text-pretty text-fg-secondary">{item.why}</p>
              <p className="mt-0.5 text-caption text-fg-tertiary">{[item.where, on(item.pages)].filter(Boolean).join(' · ')}</p>
            </li>
          ))}
        </ul>
      )}
      {unproven.length > 0 && (
        <div className="mt-4 text-body">
          <p className="font-medium">{unproven.length === 1 ? 'One number rests on your analysis alone' : `${unproven.length} numbers rest on your analysis alone`}</p>
          <p className="mt-0.5 text-pretty text-fg-secondary">{`Nothing else in your material backs them up: ${unproven.slice(0, 8).map((item) => `${item.text} (${item.label})`).join(', ')}${unproven.length > 8 ? `, and ${unproven.length - 8} more` : ''}.`}</p>
        </div>
      )}
    </Section>
  );
}

/** What the answer hangs on: tested before the slides were written, and shown so nobody is surprised in the room. */
function Tested({ deck }: { deck: Deck }) {
  const audit = deck.audit!;
  return (
    <Section title="Questions you’ll be asked" description="The answer was tested against these before the slides were written.">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <dl className="flex flex-col gap-4 text-body">
          {audit.breaks && (
            <div>
              <dt className="font-medium">When would this be wrong?</dt>
              <dd className="mt-0.5 text-pretty text-fg-secondary">{audit.breaks}</dd>
            </div>
          )}
          {(audit.base || audit.stress) && (
            <div>
              <dt className="font-medium">What if it goes badly?</dt>
              <dd className="mt-0.5 text-pretty text-fg-secondary">{`Expected: ${audit.base || '–'}`}</dd>
              <dd className="text-pretty text-fg-secondary">{`Under stress: ${audit.stress || '–'}${audit.holds === undefined ? '' : audit.holds ? ' The answer still holds.' : ' The answer no longer holds.'}`}</dd>
            </div>
          )}
          {audit.other.map((other) => (
            <div key={other.option}>
              <dt className="font-medium">{`Why not: ${other.option.charAt(0).toLowerCase()}${other.option.slice(1)}?`}</dt>
              <dd className="mt-0.5 text-pretty text-fg-secondary">{other.why}</dd>
            </div>
          ))}
        </dl>
        {audit.gates.length > 0 && (
          <div className="text-body">
            <p className="font-medium">When do we stop or change course?</p>
            <ul className="mt-2 divide-y divide-border rounded-md border border-border">
              {audit.gates.map((gate) => (
                <li key={gate.metric} className="px-4 py-3">
                  <p className="text-pretty">{`${gate.metric}: ${gate.threshold}`}</p>
                  <p className="mt-0.5 text-pretty text-fg-secondary">{`${gate.when}: ${gate.response}`}</p>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Section>
  );
}
