import { fileUrl, runAction, useActiveRuns, useFiles, useJsonFile, type RunInfo } from '@halfdesk/dashboard';
import { useEffect, useMemo } from 'react';

export type Look = 'navy' | 'crimson' | 'forest' | 'mono' | 'vivid' | 'slate' | 'terracotta';
export type Kind = 'full' | 'compile' | 'storyline' | 'slide' | 'deep';
export type Stage = 'empty' | 'questions' | 'storyline' | 'part' | 'ready';
/** Something only the person knows, and what is taken for granted when they leave it empty. */
export type Question = { ask: string; options: string[]; assume?: string };
export type Slide = {
  page: number;
  id: string;
  role: string;
  title: string;
  name: string;
  status: string;
  section?: string;
  picture?: string;
  gaps: number;
  numbers: string[];
  proves?: string;
  notes?: string[];
};
export type Figure = {
  id: string;
  label: string;
  text: string;
  period?: string;
  /** `assumed`: set for the deck because nobody gave it and no source has it. */
  kind: 'web' | 'yours' | 'assumed' | 'calculated' | 'estimate';
  grade: string;
  why: string;
  pages: number[];
  /** Pages whose numbers are worked out from this one. */
  behind?: number[];
  key: boolean;
  source?: string;
  publisher?: string;
  url?: string;
  site?: string;
  published?: string;
  excerpt?: string;
  locator?: string;
  formula?: string;
  assumptions?: string[];
  /** The numbers this one is worked out from. */
  inputs?: string[];
  checked?: 'match' | 'not_found' | 'unreachable';
};
export type Gap = { page: number; slide: string; what: string; where?: string[]; chart?: string };
export type Audit = {
  breaks: string;
  other: { option: string; verdict: string; why: string }[];
  base: string;
  stress: string;
  holds?: boolean;
  gates: { metric: string; threshold: string; when: string; response: string }[];
};
export type Kept = {
  units: number;
  corrected: { where: string; was: string; now: string; why: string; pages: number[] }[];
  unproven: { text: string; label: string; pages: number[]; key: boolean }[];
};
export type Deck = {
  title: string;
  subtitle: string;
  kind: Kind;
  stage: Stage;
  finished: boolean;
  theme: Look;
  audience: string;
  date: string;
  thought: string;
  summary: { id: string; text: string; points: string[]; slides: string[] }[];
  next: { action?: string; owner?: string; timing?: string }[];
  sections: { id: string; title: string; item: string }[];
  slides: Slide[];
  numbers: Figure[];
  gaps: Gap[];
  counts: { slides: number; content: number; numbers: number; sourced: number; calculated: number; estimates: number; gaps: number; sources: number; checked: number; web: number; figures: number };
  audit: Audit | null;
  kept: Kept | null;
  problems: string[];
  questions: Question[];
  files: { pptx?: string; xlsx?: string };
  built?: string;
  undo?: 'back' | 'forward';
};
export type Entry = { id: string; folder: string; view: string; modifiedAt: number; sample: boolean };

type Loose = Record<string, unknown>;
const isObject = (value: unknown): value is Loose => typeof value === 'object' && value !== null && !Array.isArray(value);
const list = <T,>(value: unknown): T[] => (Array.isArray(value) ? (value.filter(isObject) as T[]) : []);
const text = (value: unknown, or = ''): string => (typeof value === 'string' ? value : or);
const NONE = { slides: 0, content: 0, numbers: 0, sourced: 0, calculated: 0, estimates: 0, gaps: 0, sources: 0, checked: 0, web: 0, figures: 0 };

/** A number the agent set itself is filed with the person's own, but says so in its place: that is never "from you". */
const origin = (figure: Figure): Figure['kind'] => (figure.kind === 'yours' && !figure.excerpt && /^assum/i.test(figure.locator ?? '') ? 'assumed' : figure.kind);
/** "Assumption: a volume a pilot could reach" without the word the page says already. */
export const plain = (locator: string): string => locator.replace(/^assum\w*:?\s*/i, '').replace(/^./, (first) => first.toUpperCase());

/** view.json is written by a tool while the pages read it: whatever is missing leaves out a line, never a page. */
export function asDeck(raw: unknown): Deck | undefined {
  if (!isObject(raw)) return undefined;
  const audit = isObject(raw.audit) ? (raw.audit as Loose) : null;
  return {
    title: text(raw.title, 'Untitled deck'),
    subtitle: text(raw.subtitle),
    kind: text(raw.kind, 'full') as Kind,
    stage: text(raw.stage, 'empty') as Stage,
    finished: raw.finished === true,
    theme: text(raw.theme, 'navy') as Look,
    audience: text(raw.audience),
    date: text(raw.date),
    thought: text(raw.thought),
    summary: list<Deck['summary'][number]>(raw.summary).map((item) => ({ ...item, points: item.points ?? [], slides: item.slides ?? [] })),
    next: list(raw.next),
    sections: list(raw.sections),
    slides: list<Slide>(raw.slides).map((slide) => ({ ...slide, numbers: slide.numbers ?? [], gaps: slide.gaps ?? 0 })),
    numbers: list<Figure>(raw.numbers).map((figure) => ({ ...figure, kind: origin(figure), pages: figure.pages ?? [] })),
    gaps: list(raw.gaps),
    counts: { ...NONE, ...(isObject(raw.counts) ? raw.counts : {}) },
    audit: audit ? { breaks: text(audit.breaks), other: list(audit.other), base: text(audit.base), stress: text(audit.stress), ...(typeof audit.holds === 'boolean' ? { holds: audit.holds } : {}), gates: list(audit.gates) } : null,
    kept: isObject(raw.kept) ? { units: Number(raw.kept.units) || 0, corrected: list(raw.kept.corrected), unproven: list(raw.kept.unproven) } : null,
    problems: Array.isArray(raw.problems) ? raw.problems.map(String) : [],
    questions: raw.stage === 'questions' ? list<Question>(raw.questions).map((item) => ({ ...item, ask: text(item.ask), options: item.options ?? [] })) : [],
    files: isObject(raw.files) ? raw.files : {},
    ...(typeof raw.built === 'string' ? { built: raw.built } : {}),
    ...(raw.undo === 'back' || raw.undo === 'forward' ? { undo: raw.undo } : {}),
  };
}

/** Told after every action, so a page shows its result at once instead of when the folder is next looked at. */
const changes = new EventTarget();
function useAgain(refresh: () => void) {
  useEffect(() => {
    changes.addEventListener('deck', refresh);
    return () => changes.removeEventListener('deck', refresh);
  });
}

/** Every deck, newest first: the person's own, and the samples they haven't changed. */
export function useDecks() {
  const mine = useFiles('decks/*/view.json');
  const samples = useFiles('samples/*/view.json');
  useAgain(() => {
    mine.refresh();
    samples.refresh();
  });
  const decks = useMemo(() => {
    const entry = (sample: boolean) => (file: { path: string; modifiedAt: string | number }): Entry => {
      const folder = file.path.replace(/\/view\.json$/, '');
      return { id: folder.split('/')[1] ?? folder, folder, view: file.path, modifiedAt: Number(new Date(file.modifiedAt)), sample };
    };
    const own = (mine.data ?? []).map(entry(false)).sort((a, b) => b.modifiedAt - a.modifiedAt);
    const known = new Set(own.map((deck) => deck.id));
    return [...own, ...(samples.data ?? []).map(entry(true)).filter((deck) => !known.has(deck.id))];
  }, [mine.data, samples.data]);
  return { decks, own: decks.filter((deck) => !deck.sample).length, loading: (mine.loading && !mine.data) || (samples.loading && !samples.data), error: mine.error ?? samples.error };
}

export function useDeck(entry: Entry | null) {
  const file = useJsonFile<unknown>(entry?.view ?? null);
  useAgain(file.refresh);
  return { ...file, data: useMemo(() => asDeck(file.data), [file.data]) };
}

/** A slide's picture. The address changes when the deck does, so a redrawn slide is never the old one. */
export const pictureOf = (entry: Entry, slide: Slide | undefined): string | null => (slide?.picture ? `${fileUrl(`${entry.folder}/${slide.picture}`)}?v=${entry.modifiedAt}` : null);

/** The slide that says most about a deck at a glance: its first finished chart, else its first slide. */
export const faceOf = (deck: Deck): Slide | undefined =>
  deck.slides.find((slide) => slide.role === 'content' && slide.status === 'filled') ?? deck.slides.find((slide) => slide.role === 'content') ?? deck.slides[0];

/** The run that takes a deck from where it stands to finished. A memo or a single slide has no storyline to build on: it is made in one go. */
export const finishing = (deck: Deck): string => (deck.kind === 'compile' || deck.kind === 'slide' ? 'new-deck' : 'build-deck');

export const WORK = new Set(['new-deck', 'build-deck', 'change-slide', 'change-deck', 'fill-gaps']);
export const isGoing = (run: RunInfo) => run.status === 'running' || run.status === 'waiting';

/** The runs working on a deck now (on this one, when named). */
export function useDeckRuns(deck?: string): RunInfo[] {
  return (useActiveRuns().data ?? []).filter((run) => run.kind === 'suite' && WORK.has(run.workflow ?? '') && isGoing(run) && (!deck || run.inputs?.deck === deck));
}

export const LOOKS: { id: Look; name: string; says: string; title: string; primary: string; accent: string; bars: string; side: string; serif: boolean }[] = [
  { id: 'navy', name: 'Navy', says: 'Deep navy, one blue accent', title: '#0B1F33', primary: '#0B1F33', accent: '#2E5BFF', bars: '#B9C3CE', side: '#EDF1F6', serif: true },
  { id: 'crimson', name: 'Crimson', says: 'Charcoal, one red', title: '#222222', primary: '#3A3A3A', accent: '#C41E3A', bars: '#C8C8C8', side: '#F3F0F0', serif: false },
  { id: 'forest', name: 'Forest', says: 'Deep green', title: '#1B2A24', primary: '#1E5C45', accent: '#29A06A', bars: '#BFCBC5', side: '#EDF4F0', serif: false },
  { id: 'mono', name: 'Mono', says: 'Black and white, prints well', title: '#111111', primary: '#111111', accent: '#111111', bars: '#D2D2D2', side: '#F2F2F2', serif: true },
  { id: 'vivid', name: 'Vivid', says: 'Violet and coral, for a pitch', title: '#14112B', primary: '#5B3DF5', accent: '#FF5A36', bars: '#D8D4F7', side: '#5B3DF5', serif: false },
  { id: 'slate', name: 'Slate', says: 'Steel blue and amber', title: '#1F2933', primary: '#334E68', accent: '#E58A00', bars: '#C3CCD5', side: '#EEF1F4', serif: false },
  { id: 'terracotta', name: 'Terracotta', says: 'Warm earth', title: '#2B211C', primary: '#5A3A2E', accent: '#C4532D', bars: '#D8CEC6', side: '#F6F1EC', serif: true },
];

export const say = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** Runs a quick action and answers with its output, or throws what it says went wrong. */
export async function act<T = Loose>(name: string, inputs: Record<string, string | boolean | number>): Promise<T> {
  const result = await runAction(name, inputs);
  if (result.kind !== 'quick') return {} as T;
  const output = result.output as { ok?: boolean; problem?: string } | null;
  if (!result.ok || output?.ok === false) throw new Error(output?.problem ?? result.error ?? 'That didn’t work. Try again.');
  if (name.startsWith('deck-')) changes.dispatchEvent(new Event('deck'));
  return output as T;
}
