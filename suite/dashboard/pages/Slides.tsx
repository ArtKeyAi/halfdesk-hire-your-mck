import { Button, ChevronLeftIcon, ChevronRightIcon, ExportButton, LoadingButton, Notice, openFile, Page, PlayIcon, Popover, PopoverContent, PopoverTrigger, Segmented, Sheet, startRun, StatusDot } from '@halfdesk/dashboard';
import { useEffect, useRef, useState } from 'react';
import { Ask } from '../components/Ask';
import { Back } from '../components/Back';
import { DeckTabs } from '../components/DeckTabs';
import { Behind, KIND, named, trust } from '../components/Figures';
import { LastWord } from '../components/LastWord';
import { LookPicture, Looks } from '../components/Looks';
import { Present } from '../components/Present';
import { Progress } from '../components/Progress';
import { act, finishing, LOOKS, pictureOf, say, useDeckRuns, type Deck, type Entry, type Figure, type Look, type Slide } from '../lib/decks';
import { useNav } from '../lib/nav';
import { hasUnsaved } from './Storyline';

const IDEAS: Record<string, string[]> = {
  content: ['Use another kind of chart', 'Shorter title', 'Less text', 'Compare with last year'],
  other: ['Shorter', 'Plainer words'],
};

export function Slides({ deck, entry }: { deck: Deck; entry: Entry }) {
  const runs = useDeckRuns(entry.id);
  const { slide: at, pick: onSlide, show: turnTo } = useNav();
  const [side, setSide] = useState<'change' | 'numbers'>('numbers');
  const [shown, setShown] = useState<Figure | null>(null);
  const [presenting, setPresenting] = useState(false);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const strip = useRef<HTMLDivElement>(null);
  const slides = deck.slides.filter((slide) => slide.picture);
  const slide = slides.find((item) => item.id === at) ?? slides.find((item) => item.role === 'content') ?? slides[0];
  const index = slide ? slides.indexOf(slide) : -1;
  const go = (by: number) => {
    const next = slides[index + by];
    if (next) onSlide(next.id);
  };
  useEffect(() => {
    // Only the row of slides moves: scrollIntoView would move the page too, and hide its title in a small window.
    const row = strip.current;
    const box = row?.getBoundingClientRect();
    const now = row?.querySelector('[aria-current="true"]')?.getBoundingClientRect();
    if (!row || !box || !now) return;
    if (now.left < box.left) row.scrollLeft -= box.left - now.left + 8;
    else if (now.right > box.right) row.scrollLeft += now.right - box.right + 8;
  }, [slide?.id]);
  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      const field = (event.target as HTMLElement | null)?.closest?.('input, textarea, select, [role=dialog], [role=radiogroup], [role=group]');
      if (field || presenting) return;
      if (event.key === 'ArrowRight') go(1);
      if (event.key === 'ArrowLeft') go(-1);
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });

  if (!slide)
    return (
      <Page title={deck.title}>
        <DeckTabs />
        {runs.map((run) => <Progress key={run.id} run={run} />)}
        {runs.length === 0 && <Notice tone="neutral"><span className="flex flex-wrap items-center gap-3">There are no slides yet. <Button size="sm" onClick={() => turnTo('storyline')}>Go to the storyline</Button></span></Notice>}
      </Page>
    );
  const open = () => {
    setError(null);
    openFile({ path: `${entry.folder}/${deck.files.pptx}` }).catch(() => setError('No program on this computer opens PowerPoint files. Save a copy and open it in PowerPoint, Keynote or Google Slides.'));
  };
  const plan = deck.stage === 'storyline' && deck.kind !== 'storyline';
  const build = async () => {
    if (hasUnsaved(deck, entry)) return turnTo('storyline'); // the edits there go in first
    setStarting(true);
    setError(null);
    await startRun({ workflow: finishing(deck), inputs: { deck: entry.id } }).catch((e: unknown) => setError(say(e)));
    setStarting(false);
  };
  return (
    <Page
      title={deck.title}
      description={plan ? 'The plan, slide by slide.' : deck.subtitle || undefined}
      actions={
        <>
          <Back deck={deck} entry={entry} />
          <LookButton deck={deck} entry={entry} locked={runs.length > 0} />
          {!plan && <Button onClick={() => setPresenting(true)}><PlayIcon /> Present</Button>}
          {deck.files.pptx && <ExportButton name={`${fileName(deck.title)}.pptx`} from={`${entry.folder}/${deck.files.pptx}`}>Save a copy</ExportButton>}
          {deck.files.pptx && <Button variant={plan ? undefined : 'primary'} onClick={open}>Open in PowerPoint</Button>}
        </>
      }
    >
      <DeckTabs />
      {runs.map((run) => <Progress key={run.id} run={run} />)}
      <LastWord deck={entry.id} />
      {plan && runs.length === 0 && (
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-md border border-border-strong p-5">
          <div className="min-w-0 flex-1" style={{ minWidth: 260 }}>
            <p className="text-title-sm">This is the plan, not the finished deck</p>
            <p className="mt-1 text-body text-pretty text-fg-secondary">{`Every “?” is a number that still has to be found. Building the deck looks them up, draws the real charts and writes what they mean${deck.kind === 'deep' ? '' : ', usually in 5 to 12 minutes'}.`}</p>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <Button onClick={() => turnTo('storyline')}>Change the plan</Button>
            <LoadingButton variant="primary" loading={starting} onClick={() => void build()}>Build the deck</LoadingButton>
          </div>
        </div>
      )}
      {deck.stage === 'part' && !entry.sample && runs.length === 0 && (
        <Notice tone="neutral">
          <span className="flex flex-wrap items-center gap-3">This deck was stopped before it was finished. What is here stays. <Button size="sm" onClick={() => void startRun({ workflow: finishing(deck), inputs: { deck: entry.id } }).catch((e: unknown) => setError(say(e)))}>Finish the deck</Button></span>
        </Notice>
      )}
      {error && <Notice tone="failed">{error}</Notice>}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
        <div className="min-w-0 lg:col-span-3">
          <div className="overflow-hidden rounded-md border border-border bg-bg" style={{ aspectRatio: '16 / 9' }}>
            <img key={slide.id} src={pictureOf(entry, slide) ?? ''} alt={`Slide ${slide.page}: ${slide.title}`} className="block h-full w-full" />
          </div>
          <div className="mt-3 flex items-center justify-between gap-3">
            <span className="min-w-0 truncate text-caption text-fg-secondary">{`${slide.name}`}</span>
            <span className="flex shrink-0 items-center gap-1">
              <Button size="sm" variant="ghost" aria-label="Slide before" disabled={index <= 0} onClick={() => go(-1)}><ChevronLeftIcon /></Button>
              <span className="text-label tabular-nums">{`${slide.page} of ${deck.slides.length}`}</span>
              <Button size="sm" variant="ghost" aria-label="Next slide" disabled={index >= slides.length - 1} onClick={() => go(1)}><ChevronRightIcon /></Button>
            </span>
          </div>
          <div ref={strip} role="group" aria-label="All slides" className="mt-3 flex gap-2 overflow-x-auto p-1">
            {slides.map((item) => {
              const on = item.id === slide.id;
              return (
                <button key={item.id} type="button" aria-label={`Slide ${item.page}: ${item.title}`} aria-current={on} title={item.title} onClick={() => onSlide(item.id)} className="relative block shrink-0 overflow-hidden rounded-xs" style={{ width: 132, border: '1px solid var(--border)', boxShadow: on ? '0 0 0 2px var(--fg)' : undefined }}>
                  <img src={pictureOf(entry, item) ?? ''} alt="" loading="lazy" className="block w-full" style={{ opacity: item.status === 'ghost' ? 0.6 : 1 }} />
                  {item.gaps > 0 && item.status !== 'ghost' && <span className="absolute" style={{ right: 5, top: 5 }}><StatusDot tone="waiting" /></span>}
                </button>
              );
            })}
          </div>
        </div>
        <aside className="flex min-w-0 flex-col gap-4">
          <div><Segmented<'change' | 'numbers'> aria-label="This slide" value={side} onValueChange={setSide} options={[{ value: 'numbers', label: 'Its numbers' }, { value: 'change', label: 'Change it' }]} /></div>
          {side === 'change' ? (
            <Ask
              key={slide.id}
              deck={entry.id}
              slide={slide.id}
              workflow="change-slide"
              label={`Slide ${slide.page}: what should be different?`}
              placeholder={slide.role === 'content' ? 'Show this as a line since 2020, and put our own number next to it' : 'Make the first point about cost'}
              ideas={IDEAS[slide.role] ?? IDEAS.other!}
              button="Change this slide"
              hint="The other slides stay as they are."
            />
          ) : (
            <Numbers deck={deck} slide={slide} onShow={setShown} />
          )}
        </aside>
      </div>
      <Sheet open={shown !== null} onOpenChange={(now) => !now && setShown(null)} title="Where this number comes from">
        {shown && <Behind figure={shown} all={deck.numbers} />}
      </Sheet>
      {presenting && <Present deck={deck} entry={entry} page={slide.page} onPage={(page) => { const next = deck.slides[page - 1]; if (next) onSlide(next.id); }} onClose={() => setPresenting(false)} />}
    </Page>
  );
}

export const fileName = (title: string) => title.replace(/[\\/:*?"<>|]+/g, ' ').replace(/\s+/g, ' ').trim() || 'Deck';

const label = (figure: Figure) => `${figure.label}${named(figure) ? `, ${named(figure)}` : ''}`;

function Numbers({ deck, slide, onShow }: { deck: Deck; slide: Slide; onShow: (figure: Figure) => void }) {
  const mine = slide.numbers.flatMap((id) => deck.numbers.filter((figure) => figure.id === id));
  const gaps = deck.gaps.filter((gap) => gap.slide === slide.id);
  if (mine.length === 0 && gaps.length === 0) return <p className="text-body text-fg-secondary">{slide.role === 'content' ? 'This slide shows no numbers.' : 'The numbers here come from the slides behind it.'}</p>;
  return (
    <div className="flex flex-col gap-3">
      {gaps.length > 0 && (
        <ul className="flex flex-col gap-2 rounded-md border border-border p-3 text-body">
          {gaps.map((gap) => <li key={gap.what} className="flex items-start gap-2"><span className="inline-flex items-center" style={{ height: 20 }}><StatusDot tone="waiting" /></span><span className="min-w-0 text-pretty">{gap.what}</span></li>)}
        </ul>
      )}
      {mine.length > 0 && (
        <ul className="divide-y divide-border overflow-y-auto rounded-md border border-border" style={{ maxHeight: 460 }}>
          {mine.map((figure) => (
            <li key={figure.id}>
              <button type="button" onClick={() => onShow(figure)} className="flex w-full min-w-0 flex-col px-3 py-2 text-left hover:bg-bg-subtle transition-colors duration-120">
                <span className="flex w-full min-w-0 items-center justify-between gap-3">
                  <span className="shrink-0 text-body font-medium tabular-nums">{figure.text}</span>
                  <span className="flex min-w-0 items-center gap-1.5 text-caption text-fg-secondary"><StatusDot tone={trust(figure).tone} /> <span className="truncate">{figure.kind === 'web' ? (figure.site ?? figure.source) : KIND[figure.kind]}</span></span>
                </span>
                <span className="mt-0.5 line-clamp-2 text-body text-fg-secondary" title={label(figure)}>{label(figure)}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function LookButton({ deck, entry, locked }: { deck: Deck; entry: Entry; locked: boolean }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState<Look | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pick = (look: Look) => {
    setBusy(look);
    setError(null);
    act('deck-look', { deck: entry.id, theme: look })
      .then(() => setOpen(false))
      .catch((e: unknown) => setError(say(e)))
      .finally(() => setBusy(null));
  };
  const now = LOOKS.find((look) => look.id === (busy ?? deck.theme)) ?? LOOKS[0]!;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button disabled={locked}><span className="block overflow-hidden rounded-xs border border-border" style={{ width: 26 }}><LookPicture look={now} /></span> Look</Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="p-4" style={{ width: 440 }}>
        <Looks value={busy ?? deck.theme} onPick={pick} disabled={busy !== null} />
        <p className="mt-3 text-caption text-fg-secondary">{busy ? 'Drawing every slide again…' : 'Colors and fonts change, the words and numbers don’t.'}</p>
        {error && <Notice tone="failed">{error}</Notice>}
      </PopoverContent>
    </Popover>
  );
}

/** Used where a deck has open numbers: looks them up again, or takes in what the person knows. */
export function useFill(deck: string) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const start = async (answers: string) => {
    setBusy(true);
    setError(null);
    try {
      await act('deck-keep', { deck }).catch(() => undefined);
      await startRun({ workflow: 'fill-gaps', inputs: { deck, ...(answers ? { answers } : {}) } });
      setBusy(false);
      return true;
    } catch (e) {
      setError(say(e));
      setBusy(false);
      return false;
    }
  };
  return { busy, error, start, Button: LoadingButton };
}
