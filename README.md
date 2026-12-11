# Course assistant: Data Literacy for Managers

A small assistant that answers learner questions **only** from the course guide (`data/course_guide.md`), cites the section it used, e.g. *(§3)*, and says clearly when the guide doesn't cover something. It also includes an **access-deadline planner**, my "make it yours" idea.

Kintric intern take-home, by Jiya. Also in this repo: [BUSINESS.md](BUSINESS.md) · [REVIEW.md](REVIEW.md) · [AI_USAGE.md](AI_USAGE.md)

## Run it (about 2 minutes, no installs)

Needs Python 3.10+. Offline mode and the evaluation use only the standard library.

```bash
git clone <this repo> && cd intern-test-jiya

python -m assistant "What happens if I fail a quiz?"     # one question
python -m assistant                                      # chat; empty line to quit
python -m assistant deadline --enrolled 2026-10-01 --modules-passed 2
python -m evaluation.run_eval --offline                  # the evaluation
python -m unittest discover -s tests                     # 21 unit tests
```

Add `--debug` to any question to see the status and *why* it declined.

### Optional: plug in a language model
Without a key the assistant runs in **offline mode**: it quotes the best-matching guide sentences word for word. With a key, a model rewrites the answer in plain language, and the same safety checks still apply.

1. `cp .env.example .env` (`.env` is git-ignored; never commit keys)
2. Set **one** of these variables in `.env`, and install that provider's SDK:

| Variable | Provider | Install | Default model (`LLM_MODEL` to change) |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | Anthropic Claude | `pip install anthropic` | `claude-opus-5-5` |
| `GEMINI_API_KEY` | Google Gemini | `pip install google-genai` | `gemini-3.5-flash` |
| `OPENAI_API_KEY` (+ optional `OPENAI_BASE_URL`) | OpenAI, Groq, OpenRouter, Ollama... | `pip install openai` | `gpt-4.1-mini` |

3. Run the same commands without `--offline`. If the model call fails (bad key, no network), the assistant falls back to offline mode and says so in `--debug`.

## Which model I used
- **Google Gemini `gemini-3.5-flash`** (free tier key from Google AI Studio): **23/23**, including both partly covered questions, where it answered the covered part and said what the guide doesn't say. Results: [evaluation/results_gemini.md](evaluation/results_gemini.md)
- **Offline mode (no model):** 22/23. Results: [evaluation/results_offline.md](evaluation/results_offline.md)
- Downside I noticed: with the model, the 23 questions took about 4 minutes (~11 s per answer) vs instant offline. Fine for a chat, but worth measuring before launch (a "lite" model or lower thinking effort should be faster).

## How it works

```
question
  ├─ 1. known out-of-scope topic? (price, refunds, university credit, mentors' names)
  │       └─ yes → decline. The model is never asked.
  ├─ offline mode
  │     2. score every guide sentence (IDF-weighted keyword overlap + a small map
  │        of learner words → guide words, e.g. "exam"→quiz, "deadline"→access)
  │     3. weak best match, or question words the guide never uses → decline
  │     4. otherwise quote the best 1–2 sentences + their section numbers
  └─ model mode
        2. the whole guide (≈280 words) goes into the prompt with strict rules;
           the model returns JSON {status: answered|partial|not_covered, answer, sections}
        3. checks before the learner sees it:
           - not_covered, or no valid section cited → decline
           - any number in the answer that isn't in the cited section
             (e.g. "16 weeks" = 12 + 4) → show the guide's own sentence instead
```

### Design choices
- **Why keyword retrieval, not embeddings?** Six short sections: keyword matching is explainable, needs no install and no model, and gets 15/15 answerable questions right. Embeddings start to pay off when the guide grows to dozens of pages or learners phrase things very differently.
- **Why send the whole guide to the model?** It's tiny (~400 tokens), so sending everything avoids retrieval misses. For a longer guide I'd send only the top-k retrieved sections; the code is already split that way.
- **Why decline so readily?** The brief says a wrong answer about a deadline or certificate is worse than no answer. Every rule leans towards declining, and a decline always points to the forum (§6).
- **Why is the deadline planner plain Python?** Date arithmetic is where models make mistakes, and missing the extension window can't be undone (§5). See the docstring in `assistant/deadline.py`.

## The evaluation
`evaluation/questions.json`: **23 questions** = 15 answerable, 6 that must be declined, and 2 *partly* covered by the guide (the riskiest kind). Grading is mechanical (see `evaluation/run_eval.py`): answers must cite the right section and contain the key fact; declines must decline; partly covered questions pass only if the assistant declines or flags the gap.

**Offline: 22/23.** The miss is P01, *"What happens if I fail both attempts at a quiz?"*: it quotes the two-attempts rule but can't tell that the guide is silent about failing both. I left it as a real failure instead of adding a special case for it. It's the main argument for model mode's `partial` status, and **with Gemini it passes** (23/23): the model answers the covered part and says the guide doesn't cover the rest.

Honesty note: I tuned the matching thresholds on a separate list of practice questions, then wrote the evaluation questions with new wording. Some topics overlap, so a fresh question set from real learners is the next real test (see BUSINESS.md §5).

## Assumptions
- The guide is the only source of truth. Anything it doesn't state is "not covered", even where common sense suggests an answer.
- "12 weeks of access from the enrolment date" means access ends on enrolment date + 84 days. An extension must be requested before that date.
- Deadline planner: the final project takes about as long as one module (7 equal units of work), and the typical pace is ~6 weeks at ~3 h/week (§1). "Tight" means the typical pace would use more than 75% of the remaining time.
- The planner's inputs are typed by the learner. In a real product they'd come from enrolment records.

## What I'd do next
1. Grow the evaluation with ~200 real learner questions, especially partly covered ones.
2. Run the deadline planner nightly and nudge at-risk learners while the extension is still available (A/B test on one cohort).
3. 👍/👎 on answers + a log of declined questions, so the team sees both mistakes and gaps in the guide.
4. Hand declined questions to the forum with the question pre-filled.

## Project layout
```
data/course_guide.md      the only knowledge source (copied from the brief)
assistant/guide.py        parse the guide into §-numbered sections and sentences
assistant/retrieval.py    sentence scoring, learner-word map, out-of-scope rules
assistant/answer.py       the pipeline: decline rules, offline answers, model-output checks
assistant/llm.py          Anthropic / Gemini / OpenAI-compatible providers, .env loading
assistant/deadline.py     access-deadline and pace planner
assistant/__main__.py     command line
evaluation/               questions.json, run_eval.py, results_*.md
tests/                    unit tests (model replaced by a fake)
```
