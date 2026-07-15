"""Section-aware ingestion.

Splits a document into labelled sections so flags carry a real location and so
contradiction detection can compare section against section rather than hoping a
single flat pass notices a conflict between spans that are pages apart.
"""

from __future__ import annotations

import re
from typing import List

from .schema import Section

_HEADING_RE = re.compile(r"^\s*#{1,6}\s+(.*\S)\s*$")


def ingest(text: str) -> List[Section]:
    """Parse markdown-style text into Sections.

    Lines beginning with 1-6 '#' start a new section. Content before the first
    heading becomes a 'Preamble' section. A document with no headings becomes a
    single 'Document' section.
    """
    lines = text.splitlines()
    sections: List[Section] = []

    current_heading = None
    current_lines: List[str] = []
    offset = 0
    section_start = 0

    def flush(heading, body_lines, start):
        body = "\n".join(body_lines).strip()
        name = heading if heading is not None else "Preamble"
        # Skip an empty preamble, but keep empty titled sections for structure.
        if heading is None and not body:
            return
        sections.append(
            Section(id="S{}".format(len(sections) + 1), heading=name, text=body, start=start)
        )

    for line in lines:
        match = _HEADING_RE.match(line)
        if match:
            flush(current_heading, current_lines, section_start)
            current_heading = match.group(1).strip()
            current_lines = []
            section_start = offset + len(line) + 1
        else:
            current_lines.append(line)
        offset += len(line) + 1

    flush(current_heading, current_lines, section_start)

    if not sections:
        sections.append(Section(id="S1", heading="Document", text=text.strip(), start=0))

    return sections
