# How I used AI

I used AI heavily for this task, and this page says honestly what the AI did and what I did.

## Tools
- **Claude Code (Claude Opus 5.5)** in the Claude desktop app. It read the brief, suggested the design, wrote the code, tests and evaluation, and drafted the Markdown files, including this one (from what happened in our session).
- **Google Gemini (`gemini-3.5-flash`)**, using my own API key, is the model the assistant itself uses.

## How I guided it
1. I shared the brief PDF and asked for help building the submission.
2. When it asked which model to use, I said I would give my own API key later. So it built the assistant to work with any provider, plus an offline mode that works with no key.
3. I gave it my Gemini key and asked it to connect it and rerun the evaluation.
4. I asked whether the project was ready, and what was still left for me to do.

## What the AI got wrong
Claude found most of these by running sample questions and reading the answers:
- **Half-answer on the extension rule.** To "My access ended, can I still get an extension?" it first answered only with how to request one. It left out that extensions can't be given after access ends, so the answer sounded like "yes" when it should be "no". Fixed, and there is now a test for it.
- **"How many times can I take a quiz?" matched office hours**, because "times" matched "India time". Fixed.
- **"modules" was cut down to "modul"**, so it stopped matching "module". Fixed.
- **Old Gemini model.** It picked `gemini-2.5-flash`, which Google no longer offers to new users. I found this when I connected my key, and we switched to `gemini-3.5-flash`.
- **Wrong package versions** in `requirements.txt`, written from memory. Fixed after checking the installed versions.

## What I noticed and decided
- The default model in the code was Claude Opus 5.5, but BUSINESS.md shows a smaller model is much cheaper for a simple job like this. I chose to run it with Gemini Flash, a fast, cheap model, on my own key, and it still scored 23/23.
- Without a model, one partly covered question (P01) fails, because the offline mode can't say "the guide only covers part of this". I decided to leave that failure in the report rather than hide it.

## What I wrote by hand
- I didn't write the code by hand. My part was the decisions above, giving the API key, and reviewing the results.

## How it was checked
- 21 unit tests pass (`python -m unittest discover -s tests`).
- The evaluation scores 22/23 offline and 23/23 with Gemini. The full answers are in `evaluation/results_offline.md` and `evaluation/results_gemini.md`.
