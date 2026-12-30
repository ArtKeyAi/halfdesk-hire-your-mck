# Hire your McK for Halfdesk

[![A question becomes an 11-slide deck; a click on a number shows its source, and a title is changed](video/out/hire-your-mck.webp)](video/out/hire-your-mck.mp4)

**[Watch the film](video/out/hire-your-mck.mp4)** (31 seconds, silent).

Built on [brianlee0113/hire-your-mck](https://github.com/brianlee0113/hire-your-mck) by Brian Dongwoo Lee, the skill that does the thinking and
draws the slides. This repo puts a desktop app around it.

Say what has to be decided. You get a deck a board could read: one answer, a title on every slide that says what the slide proves, editable
PowerPoint charts, and an Excel workbook that traces every number to its source.

- **It asks what your brief leaves out,** in a few quick questions, before anything is written.
- **Read the storyline first.** Change a title or drop a slide before any research is done.
- **Bring your own files,** or let it find the numbers in public sources.
- **See where every number comes from,** with the quoted words and the page. A number it had to assume says so, and you can put in your own.
- **Change one slide in plain words.** The others stay as they are.
- **Switch between seven looks** in a few seconds.
- **Restyle a finished memo or deck.** Your numbers and conclusions stay, and slips in it are listed.

## Screenshots

![Slides: a finished deck with the numbers behind the slide](screenshots/2-slides.png)

| | |
|---|---|
| ![Decks](screenshots/1-decks.png) | ![Storyline: the argument, title by title](screenshots/3-storyline.png) |
| ![Sources: every number and where it comes from](screenshots/4-sources.png) | ![Questions you'll be asked](screenshots/5-questions.png) |

They show real decks made with the suite in 3 to 11 minutes each. The companies are made up; the market data is public.

## What you need

- **[Halfdesk](https://halfdesk.io/download)**, which is free and open source.
- **Python 3.10 or newer.** The packages (about 60 MB) go in `~/.hire-your-mck` on first use.
- **An AI that can search the web.** Pick a strong model.
- **PowerPoint only to edit a deck,** not to make or preview one.

## For developers

The whole suite is in [`suite/`](suite). To run your own copy, clone this repo, then use **Import** in Halfdesk and pick that folder.
`dev/make_sample.py` rebuilds the sample deck from the skill's own example.

## Licence

- **The skill and its examples** (`suite/skills/hire-your-mck/`, `suite/samples/`): MIT, Copyright (c) 2026 Brian Lee. The full text is in
  [`LICENSE-hire-your-mck`](LICENSE-hire-your-mck).
- **The app around it** (everything else): Apache-2.0, by ArtKey AI. The full text is in [`LICENSE`](LICENSE).

[`suite/THIRD_PARTY.md`](suite/THIRD_PARTY.md) lists what comes from brianlee0113/hire-your-mck, and the commit.

*Not affiliated with or endorsed by McKinsey & Company. "McKinsey-style" describes a style of slide writing; the design, themes and code are
original.*
