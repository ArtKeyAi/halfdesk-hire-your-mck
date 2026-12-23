import { ActionButton, Input, Notice, Page, saveParameters, Section, Skeleton, StatusDot, Switch, useParameters } from '@halfdesk/dashboard';
import { useEffect, useState, type ReactNode } from 'react';
import { Looks } from '../components/Looks';
import { Outside } from '../components/Figures';
import { act, LOOKS, say } from '../lib/decks';

type Tools = { ready: boolean; python: string; old: boolean };

/** Every setting, saved the moment it changes, for the decks made from then on. */
export function Settings() {
  const parameters = useParameters();
  const [chosen, setChosen] = useState<Record<string, string | boolean>>({});
  const [error, setError] = useState<string | null>(null);
  const [tools, setTools] = useState<Tools | null>(null);
  const check = () => void act<Tools>('check-tools', {}).then(setTools).catch((e: unknown) => setError(say(e)));
  useEffect(check, []);
  const saved = parameters.data;
  if (parameters.error) return <Page title="Settings"><Notice tone="failed">{parameters.error}</Notice></Page>;
  if (!saved) return <Page title="Settings"><Skeleton className="h-64 w-full" /></Page>;
  const values = { ...saved.values, ...chosen };
  const set = (id: string, value: string | boolean) => {
    if (saved.values[id] === value && chosen[id] === undefined) return;
    const before = chosen;
    setError(null);
    setChosen({ ...chosen, [id]: value });
    saveParameters({ values: { ...saved.values, ...chosen, [id]: value } }).catch((e: unknown) => {
      setChosen(before);
      setError(say(e));
    });
  };
  const look = LOOKS.find((item) => item.name === values.look) ?? LOOKS[0]!;
  return (
    <Page title="Settings" description="Changes save by themselves and count for the decks you make from now on.">
      {error && <Notice tone="failed">{error}</Notice>}
      <Section title="New decks">
        <div className="divide-y divide-border rounded-md border border-border">
          <Row label="Your company" hint="On the cover."><Text key={`c${saved.values.company}`} id="company" value={String(values.company ?? '')} placeholder="Harbor Grocery" onSave={(value) => set('company', value)} /></Row>
          <Row label="Line on the cover" hint="Such as Confidential, or Draft for discussion."><Text key={`f${saved.values.footer}`} id="footer" value={String(values.footer ?? '')} placeholder="Draft for discussion" onSave={(value) => set('footer', value)} /></Row>
          <Row label="Show the storyline first" hint="You read the titles before the research starts."><Switch aria-label="Show the storyline first" checked={values.pause !== false} onCheckedChange={(value) => set('pause', value)} /></Row>
        </div>
      </Section>
      <Section title="Look of new decks">
        <div className="max-w-3xl"><Looks value={look.id} onPick={(id) => set('look', LOOKS.find((item) => item.id === id)!.name)} columns={4} /></div>
      </Section>
      <Section title="Slide tools">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-md border border-border px-4 py-3">
          {!tools ? (
            <Skeleton className="h-4 w-48" />
          ) : (
            <span className="flex items-center gap-2 text-body"><StatusDot tone={tools.ready ? 'running' : 'waiting'} />{tools.ready ? `Ready, with Python ${tools.python}` : tools.old ? `Python ${tools.python} is too old. This needs 3.10 or newer, from python.org.` : 'Not on this computer yet. They’re needed once.'}</span>
          )}
          {tools && !tools.ready && !tools.old && <ActionButton name="prepare" size="sm">Get them ready</ActionButton>}
        </div>
      </Section>
      <Section title="About">
        <div className="flex max-w-2xl flex-col gap-3 text-body text-pretty text-fg-secondary">
          <p>
            The method, the slide designs and the checks are the hire-your-mck skill by Brian Dongwoo Lee, an open-source project under the MIT license. This app is built around it by Halfdesk.
          </p>
          <p><Outside url="https://github.com/brianlee0113/hire-your-mck">github.com/brianlee0113/hire-your-mck</Outside></p>
          <p>Not affiliated with or endorsed by McKinsey &amp; Company. “McKinsey-style” describes a way of writing slides; the design, the looks and the code are original.</p>
        </div>
      </Section>
    </Page>
  );
}

function Text({ id, value, placeholder, onSave }: { id: string; value: string; placeholder: string; onSave: (value: string) => void }) {
  const [now, setNow] = useState(value);
  return <Input id={id} aria-label={id === 'company' ? 'Your company' : 'Line on the cover'} value={now} placeholder={placeholder} maxLength={80} style={{ width: 280 }} onChange={(event) => setNow(event.target.value)} onBlur={() => now.trim() !== value && onSave(now.trim())} onKeyDown={(event) => event.key === 'Enter' && event.currentTarget.blur()} />;
}

function Row({ label, hint, children }: { label: string; hint: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 px-4 py-3">
      <div className="min-w-0">
        <p className="text-body font-medium">{label}</p>
        <p className="text-caption text-fg-secondary">{hint}</p>
      </div>
      <div className="shrink-0">{children}</div>
    </div>
  );
}
