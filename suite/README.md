# Hire your McK

Say what has to be decided and get the deck: a storyline that makes the case, editable PowerPoint charts, and an Excel workbook that
traces every number to its source. An AI Suite for [Halfdesk](https://halfdesk.io).

The method is the [hire-your-mck](https://github.com/brianlee0113/hire-your-mck) skill by Brian Dongwoo Lee (MIT). This suite puts a
desktop app around it.

## Pages

| Page | What you do there |
|---|---|
| **Decks** | Four ways to start, then every deck with where it stands, and what is being worked on now. The sidebar lists every deck too, with a search. A finished sample is there from the start. |
| **New deck** | What you need (a full deck, a finished analysis restyled, a storyline, one slide or a deep deck), the question, your files, who it's for, and the look. What the brief leaves out, such as the place, you're asked before it starts. |
| **A deck: Storyline** | The argument, title by title. Edit any line, move or remove slides, then build the deck. Below it: the questions you'll be asked, and what was found wrong in an analysis you gave. |
| **A deck: Slides** | Every slide as a picture, with the numbers on it and where they come from. Ask for a change to one slide, switch the look, present, or open it in PowerPoint. |
| **A deck: Sources** | Every number: its source, the quoted words, how it's worked out, and what still has to be found. Numbers it had to assume are listed apart, and you can put in your own. |
| **Settings** | Your company, a line for the cover, the look new decks start with. |

## What it needs

- **Python 3.10 or newer.** The packages it uses (about 60 MB) go in their own folder, `~/.hire-your-mck`, on first use.
- **An AI that can search the web**, connected in Halfdesk. A deck is hard work for a model, so pick a strong one.
- **PowerPoint only to edit a deck.** Making, previewing and presenting one works without it. The files are ordinary `.pptx` and `.xlsx`, so
  Google Slides and Google Sheets open them too.

## What to expect

- Measured on Windows 11 with Claude Code: a finished 11-slide deck took 7 minutes in one go, and 10 to 12 with a stop to read the
  storyline (1 to 3 minutes for the storyline itself). A one-page Word memo became 11 slides in 3 and a half minutes. A change to one
  slide took 36 to 48 seconds. Switching the look, or editing titles yourself, takes about 3 seconds and uses no AI.
- A deep deck of 30 to 60 slides takes much longer.
- A number from the web is looked up on its page a second time before the deck is finished. That shows the words are there. It doesn't show
  that the source is right, so read the key ones yourself.
- A number nobody could find stays a "?" on the slide, or becomes an estimate that says how it was worked out.
- The previews are drawn from the `.pptx` itself. Small differences in line breaks are possible in PowerPoint.

## Where your files go

Decks, files and settings stay in the suite's folder on your computer. Your AI provider gets what your agent reads, under your own account and
its terms. When it searches the web, the search words go to the search service it uses. The agent is told never to put your own numbers or names
in a search.

## Licence

Two parts, two licences: the skill is MIT, and the app around it is Apache-2.0. `THIRD_PARTY.md` says which files are which.

*Not affiliated with or endorsed by McKinsey & Company. "McKinsey-style" describes a style of slide writing; the design, themes and code are
original.*
