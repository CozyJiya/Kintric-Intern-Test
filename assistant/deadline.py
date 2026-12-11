"""'Make it yours': an access-deadline and pace check.

Why this one: "when is my deadline?" is the question learners ask most, the
one where a wrong answer costs the most (§5: an extension cannot be granted
once access has ended, so missing the window is irreversible), and the one a
language model is worst at, because it involves date arithmetic. So this is
plain, tested Python, not a prompt. It also turns the assistant from
reactive to proactive: the same check could run nightly and nudge learners
who are falling behind while the extension is still available.

Every rule below comes from the guide; assumptions are marked ASSUMPTION.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

ACCESS_WEEKS = 12  # §5
EXTENSION_WEEKS = 4  # §5, one extension only, must be requested before access ends
MODULES = 6  # §1, §2
TYPICAL_WEEKS = 6  # §1 "most learners finish in about six weeks"
TYPICAL_HOURS_PER_WEEK = 3  # §1
# ASSUMPTION: the final project takes about as long as one module, so the
# course is 7 equal units of work (6 modules + project).
UNITS = MODULES + 1
# ASSUMPTION: "tight" when the typical pace would use more than 75% of the time left.
TIGHT_RATIO = 0.75


@dataclass
class DeadlinePlan:
    status: str  # done | ended | at_risk | tight | on_track
    access_end: date
    days_left: int
    extension_available: bool
    units_left: int
    weeks_needed: float
    lines: list[str] = field(default_factory=list)

    def render(self) -> str:
        return "\n".join(self.lines)


def _fmt(d: date) -> str:
    return d.strftime("%a %d %b %Y")


def plan(
    enrolled: date,
    today: date | None = None,
    modules_passed: int = 0,
    project_passed: bool = False,
    extension_used: bool = False,
) -> DeadlinePlan:
    today = today or date.today()
    if not 0 <= modules_passed <= MODULES:
        raise ValueError(f"modules_passed must be between 0 and {MODULES}")
    if enrolled > today:
        raise ValueError("enrolment date is in the future")

    weeks_of_access = ACCESS_WEEKS + (EXTENSION_WEEKS if extension_used else 0)
    access_end = enrolled + timedelta(weeks=weeks_of_access)
    days_left = (access_end - today).days
    extension_available = not extension_used and days_left > 0
    units_left = (MODULES - modules_passed) + (0 if project_passed else 1)
    weeks_needed = round(units_left / UNITS * TYPICAL_WEEKS, 1)
    weeks_left = max(days_left, 0) / 7

    lines = [
        f"Enrolled {_fmt(enrolled)} -> access ends {_fmt(access_end)} "
        f"({weeks_of_access} weeks{' incl. your extension' if extension_used else ''}) (§5)."
    ]

    if units_left == 0:
        status = "done"
        lines.append(
            "You've passed everything. Your certificate arrives by email within 5 working days (§4)."
        )
    elif days_left <= 0:
        status = "ended"
        lines.append(
            f"Your access ended {-days_left} day(s) ago. The guide says extensions cannot be "
            "granted after access has ended (§5), so please contact the course team in the "
            "discussion forum (§6)."
        )
    else:
        lines.append(
            f"{days_left} day(s) left. Still to pass: {MODULES - modules_passed} module quiz(zes)"
            f"{'' if project_passed else ' + the final project'}."
        )
        lines.append(
            f"At the typical pace (~{TYPICAL_HOURS_PER_WEEK} h/week, §1) that's about "
            f"{weeks_needed:g} week(s) of work."
        )
        if weeks_needed > weeks_left:
            status = "at_risk"
            if extension_available:
                lines.append(
                    f"AT RISK: you likely won't finish in time. Request your one {EXTENSION_WEEKS}-week "
                    f"extension through the Help button BEFORE {_fmt(access_end)}; it can't be "
                    "granted afterwards (§5)."
                )
            else:
                hours = units_left / UNITS * TYPICAL_WEEKS * TYPICAL_HOURS_PER_WEEK / max(weeks_left, 1 / 7)
                lines.append(
                    f"AT RISK: your extension is already used, so you'd need roughly {hours:.0f} h/week "
                    "to finish. Mentors can help you prioritise in the forum (§6)."
                )
        elif weeks_needed > TIGHT_RATIO * weeks_left:
            status = "tight"
            msg = "TIGHT: doable, but with little slack for a second quiz attempt (§3)."
            if extension_available:
                msg += f" If you fall behind, request the extension before {_fmt(access_end)} (§5)."
            lines.append(msg)
        else:
            status = "on_track"
            lines.append("ON TRACK: keep going at your current pace.")

    return DeadlinePlan(status, access_end, days_left, extension_available, units_left, weeks_needed, lines)
