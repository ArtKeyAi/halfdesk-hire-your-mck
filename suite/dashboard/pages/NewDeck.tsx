import { Button, Field, formatBytes, importDropped, importFiles, Input, LoadingButton, Notice, Page, runAction, Segmented, startRun, Switch, Textarea, UploadIcon, useParameters, XIcon } from '@halfdesk/dashboard';
import { useEffect, useState, type DragEvent } from 'react';
import { Chips, Choice } from '../components/Choice';
import { Looks } from '../components/Looks';
import { act, LOOKS, say, useDeckRuns, type Kind, type Look } from '../lib/decks';
import { useNav } from '../lib/nav';

const KINDS: { kind: Kind; title: string; text: string; aside: string; ask: string; example: string }[] = [
  { kind: 'full', title: 'Full deck', text: 'Every slide finished, every number with its source.', aside: 'around 10 slides', ask: 'What has to be decided?', example: 'Our board has to decide whether to open a second warehouse in 2027, and where. We ship 40,000 parcels a month, most of them to the East Coast.' },
  { kind: 'compile', title: 'Restyle a finished analysis', text: 'Your numbers and conclusions stay as they are. Errors in it are listed, never fixed in silence.', aside: 'as long as yours', ask: 'What should it be used for?', example: 'Turn this memo into slides for the leadership meeting on Thursday.' },
  { kind: 'storyline', title: 'Storyline only', text: 'Titles, charts to fill and the data each slide needs.', aside: 'no research', ask: 'What has to be decided?', example: 'Should we enter the Texas home-care market? I want the argument first, then we collect the data.' },
  { kind: 'slide', title: 'One slide', text: 'One message with one chart.', aside: '1 slide', ask: 'What should the slide say?', example: 'Heat pumps now outsell gas furnaces in the US, and the gap is growing.' },
  { kind: 'deep', title: 'Deep deck', text: 'The question broken into its parts, each one answered in its own section.', aside: '30 to 60 slides, much longer', ask: 'What has to be decided?', example: 'Should we enter mid-market AP automation by the third quarter of 2027, and at what price?' },
];
const READERS = ['The board: approve or reject', 'The CEO: decide', 'Leadership team: agree on a plan', 'Investors: back it', 'A client: act on it'];
const ACCEPT = ['pdf', 'docx', 'pptx', 'xlsx', 'csv', 'txt', 'md'];
type Added = { path: string; name: string; size: number };

export function NewDeck({ kind, onKind }: { kind: Kind; onKind: (kind: Kind) => void }) {
  const parameters = useParameters().data;
  const nav = useNav();
  const running = useDeckRuns();
  const [name, setName] = useState('');
  const [brief, setBrief] = useState('');
  const [audience, setAudience] = useState('');
  const [files, setFiles] = useState<Added[]>([]);
  const [pasted, setPasted] = useState<string | null>(null);
  const [web, setWeb] = useState<'web' | 'files'>('web');
  const [length, setLength] = useState<'5' | '8' | '13'>('8');
  const [look, setLook] = useState<Look | null>(null);
  const [first, setFirst] = useState<boolean | null>(null);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const tools = useTools();
  const way = KINDS.find((item) => item.kind === kind)!;
  const chosen = look ?? (LOOKS.find((item) => item.name === parameters?.values.look)?.id ?? 'navy');
  const stops = kind === 'full' || kind === 'deep';
  const pause = stops && (first ?? parameters?.values.pause !== false);
  const material = files.length > 0 || Boolean(pasted?.trim());
  const missing = !name.trim() ? 'Give the deck a name.' : kind === 'compile' && !material ? 'Add the analysis: a file, or paste it.' : kind !== 'compile' && !brief.trim() ? 'Say what it is about.' : null;

  const says = <p className="text-caption text-pretty text-fg-secondary">{LOOKS.find((item) => item.id === chosen)?.says}. You can switch a finished deck in a few seconds.</p>;

  const add = async (bring: () => Promise<Added[]>) => {
    setError(null);
    try {
      const got = await bring();
      setFiles((now) => [...now, ...got]);
    } catch (e) {
      setError(say(e));
    }
  };
  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    void add(() => importDropped(event.dataTransfer.files, { accept: ACCEPT }));
  };
  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      const { deck } = await act<{ deck: string }>('deck-start', {
        brief: JSON.stringify({
          name: name.trim(), kind, brief: brief.trim(), audience: audience.trim(), theme: chosen, files: files.map((file) => file.path), pasted: pasted ?? '',
          material: kind === 'storyline' ? 'none' : kind === 'compile' ? 'files' : material ? (web === 'web' ? 'files' : 'files only') : 'web',
          ...(kind === 'full' ? { length: Number(length) } : {}), ...(stops && !pause ? { straight: true } : {}), ...(kind === 'compile' || kind === 'slide' ? { straight: true } : {}),
        }),
      });
      await startRun({ workflow: 'new-deck', inputs: { deck } });
      setName('');
      setBrief('');
      setFiles([]);
      setPasted(null);
      nav.go('decks');
    } catch (e) {
      setError(say(e));
    }
    setBusy(false);
  };

  return (
    <Page title="New deck" description="Five questions a consultant would ask first.">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
        <form
          className="flex min-w-0 flex-col gap-8 lg:col-span-3"
          onSubmit={(event) => {
            event.preventDefault();
            if (!missing && !busy) void start();
          }}
        >
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-title-sm">What do you need?</legend>
            <div role="radiogroup" aria-label="What do you need?" className="grid grid-cols-1 gap-2 lg:grid-cols-2">
              {KINDS.map((item) => <Choice key={item.kind} on={kind === item.kind} title={item.title} text={item.text} aside={item.aside} onPick={() => onKind(item.kind)} />)}
            </div>
          </fieldset>

          <div className="flex flex-col gap-4">
            <Field id="deck-name" label="Name">
              <Input id="deck-name" value={name} onChange={(event) => setName(event.target.value)} placeholder="Second warehouse, 2027" maxLength={80} />
            </Field>
            <Field id="deck-brief" label={way.ask} hint={kind === 'compile' ? 'A line on who will see it, and when. You can leave this empty.' : 'The question, what you already know, and any limit that counts: a budget, a date, a rule.'}>
              <Textarea id="deck-brief" rows={5} value={brief} onChange={(event) => setBrief(event.target.value)} placeholder={way.example} />
            </Field>
          </div>

          <div className="flex flex-col gap-3">
            <p className="text-title-sm">{kind === 'compile' ? 'The analysis' : 'Your material'}</p>
            <button
              type="button"
              onClick={() => void add(() => importFiles({ accept: ACCEPT, multiple: true, title: 'Add material' }))}
              onDragOver={(event) => {
                event.preventDefault();
                setOver(true);
              }}
              onDragLeave={() => setOver(false)}
              onDrop={drop}
              className="flex w-full items-center gap-4 rounded-md p-4 text-left hover:bg-bg-subtle transition-colors duration-120"
              style={{ border: `1.5px dashed ${over ? 'var(--fg)' : 'var(--border-strong)'}`, background: over ? 'var(--bg-muted)' : undefined }}
            >
              <span aria-hidden className="flex size-8 shrink-0 items-center justify-center rounded-full bg-bg-emphasis"><UploadIcon /></span>
              <span className="min-w-0">
                <span className="block text-body font-medium">{over ? 'Let go to add them' : 'Drop files here, or click to choose'}</span>
                <span className="block text-body text-fg-secondary">PDF, Word, PowerPoint, Excel, CSV or text. The AI you connected reads them.</span>
              </span>
            </button>
            {files.length > 0 && (
              <ul className="divide-y divide-border rounded-md border border-border">
                {files.map((file) => (
                  <li key={file.path} className="flex items-center justify-between gap-3 px-3 py-2">
                    <span className="min-w-0 truncate text-body" title={file.name}>{file.name}</span>
                    <span className="flex shrink-0 items-center gap-2 text-caption text-fg-secondary">
                      {formatBytes(file.size)}
                      <Button type="button" size="sm" variant="ghost" aria-label={`Leave out ${file.name}`} onClick={() => setFiles((now) => now.filter((item) => item.path !== file.path))}><XIcon /></Button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            {pasted === null ? (
              <div><Button type="button" size="sm" onClick={() => setPasted('')}>Paste text instead</Button></div>
            ) : (
              <Field id="deck-pasted" label="Pasted text">
                <Textarea id="deck-pasted" rows={6} value={pasted} onChange={(event) => setPasted(event.target.value)} placeholder="Notes, a memo, numbers with where they come from" autoFocus />
              </Field>
            )}
            {(kind === 'full' || kind === 'deep' || kind === 'slide') && (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-body text-fg-secondary">{material ? 'For numbers that aren’t in it' : 'With no files, the data comes from public sources on the web.'}</p>
                {material && <Segmented<'web' | 'files'> aria-label="Numbers that are missing" value={web} onValueChange={setWeb} options={[{ value: 'web', label: 'Search the web' }, { value: 'files', label: 'Leave a “?”' }]} />}
              </div>
            )}
          </div>

          <div className="flex flex-col gap-3">
            <Field id="deck-audience" label="Who is it for, and what should they do?">
              <Input id="deck-audience" value={audience} onChange={(event) => setAudience(event.target.value)} placeholder="The board: approve or reject" maxLength={120} />
            </Field>
            <Chips options={READERS} value={audience} onPick={setAudience} />
          </div>

          {stops && (
            <div className="divide-y divide-border rounded-md border border-border">
              {kind === 'full' && (
                <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
                  <span className="text-body font-medium">Length</span>
                  <Segmented<'5' | '8' | '13'> aria-label="Length" value={length} onValueChange={setLength} options={[{ value: '5', label: '5 slides' }, { value: '8', label: '8 slides' }, { value: '13', label: '13 slides' }]} />
                </div>
              )}
              <div className="flex items-center justify-between gap-4 px-4 py-3">
                <span className="min-w-0">
                  <span className="block text-body font-medium">Show me the storyline first</span>
                  <span className="block text-body text-fg-secondary">You read the titles and change what you like, before the research starts.</span>
                </span>
                <Switch aria-label="Show me the storyline first" checked={pause} onCheckedChange={setFirst} />
              </div>
            </div>
          )}

          <div className="flex flex-col gap-3 lg:hidden">
            <p className="text-title-sm">Look</p>
            <Looks value={chosen} onPick={setLook} columns="fit" />
            {says}
          </div>

          {error && <Notice tone="failed">{error}</Notice>}
          <div className="flex flex-wrap items-center gap-3">
            <LoadingButton type="submit" variant="primary" loading={busy} disabled={missing !== null}>
              {kind === 'slide' ? 'Make the slide' : kind === 'compile' ? 'Make the deck' : pause || kind === 'storyline' ? 'Write the storyline' : 'Make the deck'}
            </LoadingButton>
            <span className="text-caption text-fg-secondary">{missing ?? tools ?? (running.length > 0 ? 'Another deck is being worked on. This one starts beside it.' : kind === 'compile' ? '' : 'If your brief leaves out something the answer depends on, it asks you first.')}</span>
          </div>
        </form>

        <aside className="hidden min-w-0 lg:block">
          <p className="mb-3 text-title-sm">Look</p>
          <Looks value={chosen} onPick={setLook} columns={2} />
          <div className="mt-3">{says}</div>
        </aside>
      </div>
    </Page>
  );
}

/** Gets the slide tools ready while the person fills in the form, the first time only. Answers with what to say about it. */
function useTools(): string | null {
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => {
    let here = true;
    act<{ ready: boolean; old: boolean }>('check-tools', {})
      .then((state) => {
        if (!here || state.ready) return;
        if (state.old) return setNote('This needs Python 3.10 or newer. Get it at python.org.');
        setNote('Getting the slide tools ready, the first time only.');
        void runAction('prepare', {}).catch((e: unknown) => here && setNote(say(e)));
      })
      .catch((e: unknown) => here && setNote(say(e)));
    return () => {
      here = false;
    };
  }, []);
  return note;
}
