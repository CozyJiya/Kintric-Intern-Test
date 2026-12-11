# Should we put a course assistant in front of learners?

**Short answer:** yes for a pilot, with two conditions: it must *decline* instead of guessing, and every answer must show its source. Numbers marked *(assumption)* are my estimates.

## 1. Who is it for?
- **Learners** who are busy working professionals studying in the evening. They need the answer to "when is my deadline / how do I get my certificate" *now*, not in 2 working days (the guide's forum response time, §6). The assistant removes that wait for the repetitive questions.
- **Corporate customers (L&D teams):** completion rates are what they buy. A learner who misses the extension window (§5, which can't be fixed afterwards) is a lost completion. The deadline planner targets exactly that.
- **Our mentors**, who get their time back for real teaching questions instead of answering "what's the pass mark" for the hundredth time.

## 2. Is it good enough?
Before real learners use it I'd want, on a larger set of real questions (≈200 taken from forum history):
- **0 confident wrong answers about deadlines, extensions, pass marks or certificates.** This is the mistake that matters most: a learner acts on it and loses their certificate. Declining wrongly is much cheaper, because the learner just asks a human.
- **≥ 95% of out-of-scope questions declined**, and **≥ 85% of in-scope questions answered** (otherwise it's just annoying).
- Every answer cites a section a human can check.

Today: offline mode scores **22/23** on my set (15/15 answers, 6/6 declines). The one miss is the dangerous kind, though: a *partly* covered question ("fail both attempts?") that got a confident partial answer. That category is the real risk, and the main reason for the model + grounding check. With Gemini (`gemini-3.5-flash`) the score is **23/23**: it flags both partly covered questions instead of over-answering. 23 questions is a smoke test, not proof, so see §5.

## 3. What does it cost?
*(assumptions: ~800 input tokens because the whole guide fits in the prompt, ~150 output; list prices Dec 2026)*
- Claude Haiku 5.5: **≈ $0.0002 per answer**. Claude Opus 5.5 (current default): **≈ $0.006–0.01**. The offline mode is free.
- A person answering: ~4 minutes at ~₹600/hour fully loaded *(assumption)* ≈ ₹40 ≈ **$0.50 per answer**.
- So it's **50–2,500× cheaper per answer**. Even at 10,000 questions a month that's $2–100, so model cost isn't the deciding factor. Trust is. I'd pilot on the cheapest model that passes the evaluation.

## 4. What happens when it is wrong?
- **Prevent it:** known risky topics (price, refunds, credit) never reach the model; any number in a model answer must appear in the cited section, or we show the guide's own sentence instead.
- **Find out:** a 👍/👎 on every answer, plus a log of declined questions. Mentors review a weekly sample of 👎 answers and declines. A spike in declines on one topic means *the guide* has a gap (e.g. refunds), which is useful product feedback in itself.
- **Fix it:** add the case to the evaluation set *first*, then fix the prompt, rules or guide, and re-run before releasing. Deadline-related errors get same-day review and a correction message to affected learners.

## 5. What next (two more weeks)?
1. **Test on real questions (week 1).** Pull a few hundred real forum/email questions and grow the evaluation set, especially the partly covered ones. That's the only way to know whether "good enough" is true, and it's cheap.
2. **Proactive deadline nudges (week 2).** Run the deadline planner nightly over enrolment data and email learners who are "at risk" *while the extension is still available*. It's the one feature that changes outcomes instead of just answering faster, and it gives customers a measurable completion-rate story. I'd A/B test it on one cohort.
3. Then: hand over to a human in the forum (with the question pre-filled) when it declines, so declining never feels like a dead end.
