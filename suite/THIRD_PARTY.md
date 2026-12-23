# Third-party code and text in Hire your McK

This suite has two parts, under two licences.

| Part | Files | Licence | Copyright |
|---|---|---|---|
| The skill: the method, the slide designs, the renderer, the checks and the example decks | `skills/hire-your-mck/` | MIT, in `third_party/hire-your-mck/LICENSE` | Copyright (c) 2026 Brian Lee |
| The sample deck | `samples/cobalt-ledger/`, made from the skill's example `cobalt-ledger.json` | MIT, as above | Copyright (c) 2026 Brian Lee |
| The desktop app around it | everything else: `dashboard/`, `tools/`, `suite.yaml`, `AGENTS.md`, `icon.png` | Apache-2.0, in `LICENSE` | ArtKey AI |

## brianlee0113/hire-your-mck

- **Source:** <https://github.com/brianlee0113/hire-your-mck>, by Brian Dongwoo Lee.
- **Version:** 1.5.0, commit `a246c09152489aaa2f24324f9332f97f16692600` (2026-12-20).
- **What changed:** nothing. `skills/hire-your-mck/` is a copy of the repository's `plugin/skills/hire-your-mck/`. Its README, its research notes
  and its build tools aren't included.
- **`AGENTS.md`** sums up the skill's rules and refers to its files. The scripts in `tools/` run the skill's `check.py`, use its renderer and
  its `verify.py`, and draw the previews from the `.pptx` it makes.
- **Map outlines** in `skills/hire-your-mck/scripts/renderer/geo/` are built from [Natural Earth](https://www.naturalearthdata.com/), which is in the
  public domain.

The skill isn't affiliated with or endorsed by McKinsey & Company, and neither is this suite. "McKinsey-style" describes a style of slide writing;
the design, themes and code are original.

## Installed on first use, not included

These Python packages go in `~/.hire-your-mck` the first time a deck is made, each under its own licence: python-pptx (MIT), openpyxl (MIT),
jsonschema (MIT), Pillow (MIT-CMU), pypdf (BSD-3-Clause), and what they need themselves, such as lxml (BSD-3-Clause).

The skill suggests PyMuPDF for reading PDF sources. This suite uses pypdf instead, because PyMuPDF is under the AGPL.
