# Code review: enrolment lookup + notify PR

Thanks for putting this up. The intent is clear and it's small enough to review properly. Below are my comments, most important first. The first three are things I'd want fixed before merging; the rest are improvements that would make it easier to maintain. Line numbers refer to the PR as submitted.

## Must fix before merge

**1. Line 3: an API key is committed to the code.**
Even though it's fake here, the `kt_live_` prefix suggests a production key, and anything committed stays in git history even after it's deleted. Anyone with read access to the repo (or a fork, or a CI log) could send email as us.
*Suggestion:* read it from the environment (`os.environ["MAIL_API_KEY"]`), keep it in a git-ignored `.env` locally and in the secret manager in deployment, and fail loudly at start-up if it's missing. If this had been a real key, it would also need rotating now and scrubbing from history.

**2. Lines 8 and 19: SQL built by string concatenation (SQL injection).**
`d["learner"]` / `d["course"]` go straight into the query. A value like `x' OR '1'='1` returns every enrolment in the table, so one learner could see everyone's courses, or worse.
*Suggestion:* use parameters and let sqlite3 do the quoting: `cur.execute("SELECT ... WHERE learner_id = ?", (learner_id,))`. This one is quick to fix and removes the whole class of bug.

**3. Lines 28–33: notification failures disappear silently.**
- The bare `except: pass` (32–33) swallows *everything*, including typos, bad keys and even `KeyboardInterrupt`. If the mail provider is down, learners don't get their deadline emails and nobody finds out. For us that's the worst kind of bug: invisible, and it costs learner trust.
- `requests.post` (29) has no `timeout`, so one slow response can hang the caller indefinitely.
- The HTTP status is never checked, so a 401 or 500 counts as "sent".

*Suggestion:* add `timeout=10`, call `response.raise_for_status()`, catch `requests.RequestException` specifically, log it with the learner id (not the message body), and return `True`/`False` (or raise) so the caller can retry or queue it.

## Should fix

**4. Lines 6–7 and 17–18: connections are opened but never closed.**
Each call leaks a connection, and with SQLite that can leave the file locked. Using `with closing(sqlite3.connect(DB_PATH)) as conn:` (or a shared connection) fixes it. The path `"app.db"` is also relative to wherever the process starts, so I'd move it into config.

**5. Lines 8/12–13 and 19/23–24: `SELECT *` plus positional indexes (`r[1]`, `r[2]`, `r[3]`).**
If someone adds or reorders a column, this silently returns the wrong field, with no error. Selecting named columns (`SELECT course_id, status ...`) makes it explicit. Also, filtering with `AND status = 'active'` in SQL is cheaper than fetching every row and filtering in Python (lines 11–12, 22–23).

**6. Lines 5–25: `get` and `get2` are near-duplicates with unclear names.**
Names like `get2`, `d`, `res` and `r` make the reader work out what they mean. I'd suggest one small private helper for the query, plus two clearly named functions such as `active_courses_for_learner(learner_id: str)` and `active_learners_for_course(course_id: str)`. Taking the id directly instead of a dict also makes the inputs obvious and easier to test.

## Worth discussing

**7. Who is allowed to call these?** `get2` returns every active learner on a course. If it's reachable from a learner-facing endpoint, it needs a permission check. It's personal data, and our corporate customers will expect us to be strict about it.

**8. Line 31: what is `learner`?** An id or an email address? A docstring or type hint would answer that. We're also sending learner data to a third-party mail API, so it's worth checking it's covered by our data processing agreement.

**9. Tests.** A couple of small tests would protect the fixes above: one passing a quote character as the learner id, and one where the mail API returns 500 or times out.

Happy to pair on any of this. Items 1–3 are maybe 20 minutes of work in total.
