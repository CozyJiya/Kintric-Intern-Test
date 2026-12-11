"""Load the course guide (data/course_guide.md) into numbered sections."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

GUIDE_PATH = Path(__file__).resolve().parent.parent / "data" / "course_guide.md"


@dataclass(frozen=True)
class Section:
    number: int  # 1..6, shown to learners as "§1".."§6"
    title: str
    text: str
    sentences: tuple[str, ...] = field(default=())

    @property
    def label(self) -> str:
        return f"§{self.number}"


def _split_sentences(text: str) -> tuple[str, ...]:
    # The guide is plain prose, so splitting on ". " is enough.
    # Lookbehind keeps the full stop with its sentence.
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
    # Keep the "Module 1: ... Module 6: ..." list together as one unit, so a
    # question like "what are the modules?" gets the whole list, not 2 of 6.
    merged: list[str] = []
    for p in parts:
        if merged and re.match(r"^Module \d+:", p) and re.match(r"^Module \d+:", merged[-1]):
            merged[-1] += " " + p
        else:
            merged.append(p)
    return tuple(merged)


def load_guide(path: Path = GUIDE_PATH) -> list[Section]:
    """Parse '## §N Title' headings followed by one paragraph of text."""
    sections: list[Section] = []
    current: tuple[int, str] | None = None
    lines: list[str] = []

    def flush() -> None:
        if current is not None:
            text = " ".join(l.strip() for l in lines if l.strip())
            sections.append(Section(current[0], current[1], text, _split_sentences(text)))

    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s*§(\d+)\s+(.*)$", line)
        if m:
            flush()
            current, lines = (int(m.group(1)), m.group(2).strip()), []
        elif current is not None:
            lines.append(line)
    flush()

    if not sections:
        raise ValueError(f"No '## §N' sections found in {path}")
    return sections


def guide_as_prompt_text(sections: list[Section]) -> str:
    """The whole guide, formatted for a model prompt."""
    return "\n\n".join(f"{s.label} {s.title}\n{s.text}" for s in sections)
