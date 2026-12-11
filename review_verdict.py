"""Keep a missing model verdict visibly unresolved in draft review output."""

import re

_FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
_VERDICT = re.compile(r"^ {0,3}(?:\*\*Verdict\*\*\s*:|\*\*Verdict:\*\*|Verdict\s*:)\s*(.*)$", re.I)
_KNOWN_VERDICTS = {"APPROVED", "APPROVED WITH COMMENTS", "NEEDS WORK", "BLOCKED"}
_UNRESOLVED = "No verdict returned; human review needed."


def ensure_review_verdict(markdown: str) -> str:
    """Keep an explicit verdict or append a neutral human-review notice."""
    fence = ""
    for line in markdown.splitlines():
        marker = _FENCE.match(line)
        if marker:
            token, rest = marker.groups()
            if not fence:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not rest.strip():
                fence = ""
            continue
        if fence:
            continue
        field = _VERDICT.fullmatch(line)
        if not field:
            continue
        value = field[1].strip().strip(chr(96) + "*").strip()
        if value == _UNRESOLVED:
            return markdown
        value = value.lstrip("✅⚠️🛑 ").upper()
        if value in _KNOWN_VERDICTS:
            return markdown

    # Close an unfinished code example so the warning remains visible.
    separator = f"\n{fence}\n\n" if fence else "\n\n"
    notice = "### ⚖️ Mergeability Verdict\n" + f"**Verdict**: {_UNRESOLVED}"
    return markdown.rstrip() + separator + notice if markdown.strip() else notice
