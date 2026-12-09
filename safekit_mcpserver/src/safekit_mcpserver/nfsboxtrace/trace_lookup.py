#!/usr/bin/env python3
# Copyright 2026 Eviden
"""
Trace event lookup for nfsbox middleware.

Given a formatted trace line (as output by dumpTrace / safetrcdump), identifies the
symbolic trace ID and its semantic description from the traces_*.md documentation files.

Usage as a module:
    from safekit_mcpserver.nfsboxtrace.trace_lookup import TraceLookup

    lookup = TraceLookup()                         # loads from default md_dir
    result = lookup.search("(lock) req=0x1234 lock fhcache=0xabcd id=0x5678")
    # result: {"name": "TRC_LOCK_REQ", "description": "..."}  or None

The input can be:
  - A full trace line with timestamp+thread prefix:
      "14:23:01.123  a4c   (lock) req=0x1234 lock fhcache=0xabcd id=0x5678"
  - Just the message part:
      "(lock) req=0x1234 lock fhcache=0xabcd id=0x5678"
"""

import re
import os
import glob


# Regex to strip the timestamp + thread prefix from a dumpTrace line:
#   "14:23:01.123  a4c  * (lock) ..."  or  "2024-01-15 14:23:01.123  a4c   (lock) ..."
_PREFIX_RE = re.compile(
    r"^"
    r"(?:\d{4}[-/]\d{2}[-/]\d{2}\s+)?"  # optional date
    r"(?:\d{1,2}:\d{2}:\d{2}(?:\.\d+)?\s+)?"  # optional time
    r"(?:[0-9a-fA-F]+\s+)?"  # optional thread id (hex)
    r"[* ]?\s*"  # optional current-slot marker
)


class TraceLookup:
    """Look up nfsbox trace events from formatted trace output.

    Parses ``traces_*.md`` documentation files on construction and exposes
    a :meth:`search` method that maps a formatted trace line to its symbolic
    name and description.
    """

    def __init__(self, md_dir: str | None = None):
        if md_dir is None:
            md_dir = os.path.dirname(os.path.abspath(__file__))
        self._events = self._parse_md_files(md_dir)
        self._lookup_table = self._build_lookup_table(self._events)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(self, trace_line: str) -> dict | None:
        """Match a formatted trace event and return its identity.

        Parameters
        ----------
        trace_line:
            A fully formatted trace line, optionally including the
            ``dumpTrace`` timestamp/thread prefix.

        Returns
        -------
        dict or None
            ``{"name": "<symbolic name>", "description": "<description>"}``
            for the best match, or ``None`` if no match is found.
        """
        candidates = [trace_line.strip()]
        stripped = self._strip_prefix(trace_line.strip())
        if stripped != candidates[0]:
            candidates.append(stripped)

        best_match = None
        for candidate in candidates:
            for regex, ev in self._lookup_table:
                if regex.fullmatch(candidate):
                    return {"name": ev["name"], "description": ev["description"]}
                if best_match is None and regex.search(candidate):
                    best_match = ev

        if best_match is not None:
            return {"name": best_match["name"], "description": best_match["description"]}
        return None

    @property
    def events(self) -> list[dict]:
        """All parsed trace event descriptors."""
        return list(self._events)

    @property
    def lookup_table(self) -> list[tuple[re.Pattern, dict]]:
        """All compiled regex patterns and their corresponding trace event descriptors."""
        return list(self._lookup_table)
    
    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _strip_prefix(line: str) -> str:
        """Strip the dumpTrace timestamp/thread prefix, returning the message part."""
        m = _PREFIX_RE.match(line)
        if m and m.end() > 0:
            return line[m.end():]
        return line

    @staticmethod
    def _parse_md_files(md_dir: str) -> list[dict]:
        """Parse all traces_*.md files and return a list of trace event descriptors."""
        events = []
        md_pattern = os.path.join(md_dir, "traces_*.md")
        for md_path in sorted(glob.glob(md_pattern)):
            source_file = os.path.basename(md_path)
            c_file = source_file.replace("traces_", "").replace(".md", ".c")

            with open(md_path, "r", encoding="utf-8") as f:
                content = f.read()

            sections = re.split(r"^### ", content, flags=re.MULTILINE)
            for section in sections[1:]:
                lines = section.strip().split("\n")
                if not lines:
                    continue

                sym_name = lines[0].strip()

                fmt_match = re.search(r"\*\*Format:\*\*\s*`([^`]*)`", section)
                if not fmt_match:
                    continue
                fmt_str = fmt_match.group(1)

                level = None
                level_match = re.search(r"\*\*Level:\*\*\s*(.+)", section)
                if level_match:
                    level = level_match.group(1).strip()

                desc_lines = []
                past_level = False
                for line in lines:
                    if line.startswith("**Level:**"):
                        past_level = True
                        continue
                    if past_level:
                        if line.strip() == "---":
                            break
                        desc_lines.append(line)
                description = "\n".join(desc_lines).strip()

                events.append({
                    "name": sym_name,
                    "format": fmt_str,
                    "level": level,
                    "description": description,
                    "source": c_file,
                    "md_file": os.path.basename(md_path),
                })

        return events

    @staticmethod
    def _printf_fmt_to_regex(fmt_str: str) -> str:
        """Convert a printf-style format string to a regex pattern."""
        result = ""
        i = 0
        while i < len(fmt_str):
            ch = fmt_str[i]
            if ch == "%" and i + 1 < len(fmt_str):
                i += 1
                if fmt_str[i] == "%":
                    result += "%"
                    i += 1
                    continue

                while i < len(fmt_str) and fmt_str[i] in "-+ 0#":
                    i += 1
                while i < len(fmt_str) and fmt_str[i].isdigit():
                    i += 1
                if i < len(fmt_str) and fmt_str[i] == ".":
                    i += 1
                    while i < len(fmt_str) and fmt_str[i].isdigit():
                        i += 1
                while i < len(fmt_str) and fmt_str[i] in "lhLzjt":
                    i += 1
                if i < len(fmt_str):
                    conv = fmt_str[i]
                    i += 1
                    if conv in ("d", "i"):
                        result += r"-?\d+"
                    elif conv in ("u",):
                        result += r"\d+"
                    elif conv in ("x", "X"):
                        result += r"[0-9a-fA-F]+"
                    elif conv == "p":
                        result += r"(?:0x)?[0-9a-fA-F]+"
                    elif conv == "s":
                        result += r".*?"
                    elif conv == "c":
                        result += r"."
                    elif conv in ("f", "e", "g", "E", "G"):
                        result += r"-?[\d.]+(?:[eE][+-]?\d+)?"
                    else:
                        result += r".+?"
            elif ch == "\n":
                i += 1
                continue
            else:
                result += re.escape(ch)
                i += 1

        return result

    @classmethod
    def _build_lookup_table(cls, events: list[dict]) -> list[tuple[re.Pattern, dict]]:
        """Build a list of (compiled_regex, event) pairs for matching."""
        table = []
        for ev in events:
            try:
                pattern = cls._printf_fmt_to_regex(ev["format"])
                regex = re.compile(pattern)
                table.append((regex, ev))
            except re.error:
                pass
        return table

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Trace event lookup for nfsbox middleware.")
    parser.add_argument("trace_line", help="A formatted trace line to look up.", nargs="?", default="")
    parser.add_argument("--md-dir", help="Directory containing traces_*.md files.", default=None)
    parser.add_argument("--list-events", action="store_true", help="List all parsed trace events and exit.")
    args = parser.parse_args()

    lookup = TraceLookup(md_dir=args.md_dir)
    if args.list_events:
        for ev in lookup.events:
            print(f"{ev['name']}: {ev['description']}")
        for lookup_entry in lookup.lookup_table:
            regex, ev = lookup_entry
            print(f"Regex: {regex.pattern} -> {ev['name']}")
        exit(0)

    result = lookup.search(args.trace_line)
    if result:
        print(f"Found: {result['name']}\nDescription:\n{result['description']}")
    else:
        print("No match found.")