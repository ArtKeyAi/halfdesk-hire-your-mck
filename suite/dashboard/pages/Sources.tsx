import { Button, ExportButton, formatCount, LoadingButton, Metric, Metrics, Notice, openFile, Page, SearchInput, Section, Segmented, Sheet, StatusDot, Table, Textarea, Toolbar, usePages } from '@halfdesk/dashboard';
import { useState } from 'react';
import { DeckPicker, WithDeck } from '../components/DeckPicker';
import { Behind, KIND, named, trust } from '../components/Figures';
import { Progress } from '../components/Progress';
import { useDeckRuns, type Deck, type Entry, type Figure } from '../lib/decks';
import { fileName, useFill } from './Slides';

type Filter = 'all' | 'key' | 'web' | 'worked' | 'check';
const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'key', label: 'In titles' },
  { value: 'web', label: 'From sources' },
  { value: 'worked', label: 'Worked out' },
  { value: 'check', label: 'Look at these' },
];
const doubt = (figure: Figure) => figure.checked === 'not_found' || figure.checked === 'unreachable' || figure.grade === 'C';

export function Sources({ chosen, onChoose, onSlide }: { chosen: string | null; onChoose: (id: string) => void; onSlide: (id: string) => void }) {
  return (
    <WithDeck title="Sources" chosen={chosen}>
      {(deck, entry, decks) => <Book key={entry.id} deck={deck} entry={entry} decks={decks} onChoose={onChoose} onSlide={onSlide} />}
    </WithDeck>
  );
}

function Book({ deck, entry, decks, onChoose, onSlide }: { deck: Deck; entry: Entry; decks: Entry[]; onChoose: (id: string) => void; onSlide: (id: string) => void }) {
  const [filter, setFilter] = useState<Filter>('all');
  const [search, setSearch] = useState('');
  const [open, setOpen] = useState(false);
  const [shown, setShown] = useState<Figure | null>(null);
  const [error, setError] = useState<string | null>(null);
  const runs = useDeckRuns(entry.id);
  const pages = usePages();
  const { counts } = deck;
  const used = deck.numbers.filter((figure) => figure.pages.length > 0 || figure.kind !== 'calculated');
  const find = search.trim().toLowerCase();
  const rows = used.filter(
    (figure) =>
      (filter === 'all' || (filter === 'key' && figure.key) || (filter === 'web' && (figure.kind === 'web' || figure.kind === 'yours')) || (filter === 'worked' && (figure.kind === 'calculated' || figure.kind === 'estimate')) || (filter === 'check' && doubt(figure))) &&
      (!find || [figure.label, figure.text, figure.source, figure.publisher, figure.site, figure.excerpt].some((text) => text?.toLowerCase().includes(find))),
  );
  const doubts = used.filter(doubt).length;
  const book = deck.files.xlsx;
  const show = (page: number) => {
    const slide = deck.slides[page - 1];
    if (!slide) return;
    onChoose(entry.id);
    onSlide(slide.id);
    pages.go('slides');
  };
  return (
    <Page
      title={<DeckPicker title={deck.title} entry={entry} decks={decks} onChoose={onChoose} />}
      description="Every number on the slides, where it comes from, and what still has to be found."
      actions={
        <>
          {book && <ExportButton name={`${fileName(deck.title)} sources.xlsx`} from={`${entry.folder}/${book}`}>Save the workbook</ExportButton>}
          {book && <Button onClick={() => openFile({ path: `${entry.folder}/${book}` }).catch(() => setError('No program on this computer opens Excel files. Save the workbook and open it in Excel, Numbers or Google Sheets.'))}>Open in Excel</Button>}
        </>
      }
    >
      {runs.map((run) => <Progress key={run.id} run={run} />)}
      {error && <Notice tone="failed">{error}</Notice>}
      <Metrics>
        <Metric label="Numbers on slides" value={formatCount(counts.numbers)} hint={counts.figures > 0 ? `Built on ${formatCount(counts.figures)} figures from ${counts.sources === 1 ? '1 source' : `${formatCount(counts.sources)} sources`}` : 'None yet'} />
        <Metric label="Found on their page" value={counts.web ? `${formatCount(counts.checked)} of ${formatCount(counts.web)}` : '–'} hint={counts.web ? 'Looked up a second time' : 'No numbers from the web'} />
        <Metric label="Worked out" value={formatCount(counts.calculated + counts.estimates)} hint={counts.estimates > 0 ? counts.estimates === 1 ? '1 of them an estimate' : `${formatCount(counts.estimates)} of them estimates` : 'With a live Excel formula'} />
        <Metric label="Still open" value={<span className="inline-flex items-center gap-2">{formatCount(counts.gaps)}{counts.gaps > 0 && <StatusDot tone="waiting" />}</span>} hint={counts.gaps > 0 ? 'Shown as “?” on the slides' : 'No “?” left on a slide'} />
      </Metrics>
      {deck.gaps.length > 0 && <Open deck={deck} entry={entry} locked={runs.length > 0} onPage={show} />}
      <Section title="Numbers">
        <Toolbar end={<SearchInput value={search} onChange={setSearch} placeholder="Search numbers or sources" />}>
          <Segmented<Filter> aria-label="Which numbers" value={filter} onValueChange={setFilter} options={FILTERS.filter((item) => item.value !== 'check' || doubts > 0)} />
        </Toolbar>
        <Table<Figure>
          rows={rows}
          rowKey={(figure) => figure.id}
          selectedKey={open ? (shown?.id ?? null) : null}
          onRowClick={(figure) => {
            setShown(figure);
            setOpen(true);
          }}
          empty={used.length === 0 ? 'No numbers yet. They come in when the deck is built.' : 'No number matches.'}
          columns={[
            { key: 'text', title: 'Number', width: '120px', value: (figure) => figure.text, render: (figure) => <span className="font-medium tabular-nums">{figure.text}</span> },
            { key: 'label', title: 'What it is', value: (figure) => figure.label, render: (figure) => <>{figure.label}{named(figure) ? <span className="text-fg-tertiary">{`, ${named(figure)}`}</span> : null}</> },
            { key: 'source', title: 'Where from', value: (figure) => figure.source ?? '', render: (figure) => (figure.kind === 'web' || figure.kind === 'yours' ? (figure.publisher ?? figure.source ?? '–') : KIND[figure.kind]) },
            { key: 'state', title: 'Checked', width: '170px', value: (figure) => trust(figure).word, render: (figure) => <span className="inline-flex items-center gap-1.5 align-top"><StatusDot tone={trust(figure).tone} /> {trust(figure).word}</span> },
            { key: 'page', title: 'Page', width: '96px', numeric: true, value: (figure) => figure.pages[0] ?? 100 + (figure.behind?.[0] ?? 900), render: (figure) => (figure.pages.length ? figure.pages.slice(0, 3).join(', ') : figure.behind ? <span className="text-fg-tertiary" title={`Used to work out a number on page ${figure.behind[0]}`}>{`behind ${figure.behind[0]}`}</span> : '–') },
          ]}
        />
      </Section>
      <Sheet open={open && shown !== null} onOpenChange={setOpen} title="Where this number comes from" actions={shown && shown.pages.length > 0 ? <Button size="sm" onClick={() => show(shown.pages[0]!)}>{`Show on page ${shown.pages[0]}`}</Button> : undefined}>
        {shown && <Behind figure={shown} all={deck.numbers} />}
      </Sheet>
    </Page>
  );
}

function Open({ deck, entry, locked, onPage }: { deck: Deck; entry: Entry; locked: boolean; onPage: (page: number) => void }) {
  const [answers, setAnswers] = useState('');
  const fill = useFill(entry.id);
  const ghost = deck.stage === 'storyline' || deck.kind === 'storyline';
  return (
    <Section title={ghost ? 'Data to collect' : 'Still open'} description={ghost ? 'What each slide needs before it can be finished.' : 'Nobody made these up: the slide shows a “?” until there is a source.'}>
      <ul className="divide-y divide-border rounded-md border border-border">
        {deck.gaps.map((gap, i) => (
          <li key={`${gap.slide}-${i}`} className="flex items-start gap-4 px-4 py-3">
            <Button size="sm" variant="ghost" onClick={() => onPage(gap.page)}>{`Page ${gap.page}`}</Button>
            <div className="min-w-0 flex-1 text-body">
              <p className="text-pretty">{gap.what}</p>
              {gap.where && gap.where.length > 0 && <p className="mt-0.5 text-pretty text-fg-secondary">{`Look in: ${gap.where.join(', ')}`}</p>}
            </div>
          </li>
        ))}
      </ul>
      {!ghost && (
        <div className="mt-4 flex flex-col gap-3">
          <label htmlFor="answers" className="text-label">Know one of them? Write it here, and where it’s from.</label>
          <Textarea id="answers" rows={3} value={answers} onChange={(event) => setAnswers(event.target.value)} placeholder="Churn last year was 4.2%, from our CRM export of 12 January" />
          {fill.error && <Notice tone="failed">{fill.error}</Notice>}
          <div>
            <LoadingButton loading={fill.busy} disabled={locked} onClick={() => void fill.start(answers.trim()).then((ok) => ok && setAnswers(''))}>{answers.trim() ? 'Use these' : 'Look them up again'}</LoadingButton>
          </div>
        </div>
      )}
    </Section>
  );
}
