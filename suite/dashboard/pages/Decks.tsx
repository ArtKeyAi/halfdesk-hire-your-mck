import { Button, ErrorBoundary, Notice, Page, Section, SetupChecklist, Skeleton, usePages } from '@halfdesk/dashboard';
import { DeckCard } from '../components/DeckCard';
import { Progress } from '../components/Progress';
import { Asking } from '../components/Questions';
import { pictureOf, useDeck, useDeckRuns, useDecks, type Deck, type Entry, type Kind } from '../lib/decks';
import { useNav } from '../lib/nav';

const WAYS: { kind: Kind; title: string; text: string }[] = [
  { kind: 'full', title: 'Make a full deck', text: 'From a decision to finished slides, with the data looked up for you.' },
  { kind: 'compile', title: 'Restyle a finished analysis', text: 'Your memo or draft deck, same numbers and conclusions, clearer slides.' },
  { kind: 'storyline', title: 'Sketch a storyline', text: 'Only the titles and the charts to fill, before any data.' },
  { kind: 'slide', title: 'Make one slide', text: 'One message, one chart, ready to paste into your own deck.' },
];

/** The sample, as a row of its slides: what comes out, before anything goes in. */
function Sample({ entry, onOpen }: { entry: Entry; onOpen: (deck: Deck) => void }) {
  const deck = useDeck(entry).data;
  if (!deck) return <Skeleton className="h-48 w-full" />;
  const picks = [2, 4, 7, 8].flatMap((page) => deck.slides.filter((slide) => slide.page === page));
  return (
    <button type="button" onClick={() => onOpen(deck)} className="flex w-full min-w-0 flex-col gap-4 rounded-md border border-border bg-bg-subtle p-5 text-left hover:bg-bg-muted transition-colors duration-120">
      <span className="grid w-full grid-cols-2 gap-3 lg:grid-cols-4">
        {picks.map((slide) => <img key={slide.id} src={pictureOf(entry, slide) ?? ''} alt={slide.title} className="block w-full rounded-xs border border-border" />)}
      </span>
      <span className="flex w-full flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <span className="text-title-sm">{deck.title}</span>
        <span className="text-body text-fg-secondary">{`A made-up company, real public data. ${deck.counts.slides} slides, ${deck.counts.numbers} numbers, all traced.`}</span>
      </span>
    </button>
  );
}

export function Decks({ onKind }: { onKind: (kind: Kind) => void }) {
  const { decks, own, loading, error } = useDecks();
  const runs = useDeckRuns();
  const pages = usePages();
  const nav = useNav();
  const open = (entry: Entry) => (deck: Deck) => {
    nav.open(entry.id, ['storyline', 'empty', 'questions'].includes(deck.stage) ? 'storyline' : 'slides');
    pages.go('deck');
  };
  const show = (id: string) => {
    nav.open(id, 'slides');
    pages.go('deck');
  };
  const start = (kind: Kind) => {
    onKind(kind);
    pages.go('new');
  };
  if (error) return <Page title="Decks"><Notice tone="failed">{error}</Notice></Page>;
  const first = own === 0 && runs.length === 0;
  return (
    <Page
      title={first ? undefined : 'Decks'}
      description={first ? undefined : 'Every deck, with its PowerPoint file and the workbook behind its numbers.'}
      actions={first ? undefined : <Button variant="primary" onClick={() => start('full')}>New deck</Button>}
    >
      <SetupChecklist />
      {first && !loading && (
        <div className="mx-auto flex w-full max-w-3xl flex-col items-center gap-3 pt-8 text-center">
          <h1 className="text-display text-balance">Say what has to be decided. Get the deck.</h1>
          <p className="max-w-lg text-body text-pretty text-fg-secondary">A title on every slide that makes the case, charts you can edit in PowerPoint, and a workbook that shows where each number comes from.</p>
          <div className="mt-2"><Button variant="primary" onClick={() => start('full')}>Make your first deck</Button></div>
        </div>
      )}
      {runs.map((run) => <Progress key={run.id} run={run} onOpen={show} />)}
      {decks.filter((entry) => !entry.sample).map((entry) => <Asking key={entry.id} entry={entry} />)}
      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : (
        <Section title={first ? 'A finished one to look around in' : 'Your decks'}>
          {first ? (
            decks.map((entry) => <Sample key={entry.id} entry={entry} onOpen={open(entry)} />)
          ) : (
          <div className="grid gap-5" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))' }}>
            {decks.map((entry) => (
              <ErrorBoundary key={entry.id} title={`“${entry.id}” can’t be shown`}>
                <DeckCard entry={entry} onOpen={open(entry)} />
              </ErrorBoundary>
            ))}
          </div>
          )}
        </Section>
      )}
      <Section title="Start from">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
          {WAYS.map((way) => (
            <button key={way.kind} type="button" onClick={() => start(way.kind)} className="flex min-w-0 flex-col gap-1 rounded-md border border-border p-4 text-left hover:bg-bg-subtle transition-colors duration-120">
              <span className="text-body font-medium">{way.title}</span>
              <span className="text-body text-pretty text-fg-secondary">{way.text}</span>
            </button>
          ))}
        </div>
      </Section>
    </Page>
  );
}
