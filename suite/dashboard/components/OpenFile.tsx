import { Button, FolderIcon, Notice, openFile, revealFile } from '@halfdesk/dashboard';
import { useState } from 'react';
import { act, say } from '../lib/decks';
import { Outside } from './Figures';

const KINDS = {
  pptx: { program: 'PowerPoint', what: 'deck', web: [{ name: 'Google Slides', url: 'https://docs.google.com/presentation/' }, { name: 'PowerPoint on the web', url: 'https://powerpoint.cloud.microsoft/' }], also: ' You can present it from this page without either.' },
  xlsx: { program: 'Excel', what: 'workbook', web: [{ name: 'Google Sheets', url: 'https://docs.google.com/spreadsheets/' }, { name: 'Excel on the web', url: 'https://excel.cloud.microsoft/' }], also: ' Every number in it is on this page too.' },
} as const;

/** Opens a deck's file in the person's own program. Without one, says what else opens it, instead of nothing happening. */
export function useOpen(kind: keyof typeof KINDS, path: string) {
  const [state, setState] = useState<'none' | string | null>(null);
  const [busy, setBusy] = useState(false);
  const { program, what, web, also } = KINDS[kind];
  const open = async () => {
    setBusy(true);
    setState(null);
    // Windows answers as if it had worked when there is no program, so that is asked first.
    const here = await act<{ opens?: Record<string, boolean> }>('check-tools', {}).then((tools) => tools.opens?.[kind] !== false, () => true);
    if (!here) setState('none');
    else await openFile({ path }).catch(() => setState('none'));
    setBusy(false);
  };
  const show = () => void revealFile({ path }).catch((e: unknown) => setState(say(e)));
  const notice =
    state === null ? null : state !== 'none' ? (
      <Notice tone="failed">{state}</Notice>
    ) : (
      <Notice tone="neutral">
        <span className="flex flex-col items-start gap-3">
          <span className="text-pretty">
            <span className="font-medium">{`${program} isn’t on this computer.`}</span> {`The ${what} is an ordinary .${kind} file: show it in its folder, then drag it into one of these.${also}`}
          </span>
          <span className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button size="sm" onClick={show}><FolderIcon /> Show the file</Button>
            {web.map((place) => <Outside key={place.url} url={place.url}>{place.name}</Outside>)}
          </span>
        </span>
      </Notice>
    );
  return { open: () => void open(), busy, notice };
}
