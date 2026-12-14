#!/usr/bin/env python3
"""Fail the release when published content carries a licensed mapping identifier.

SafeRx's owner policy: DrugBank ids, WHO ATC codes, RxNorm/RxCUI, UNII and the internal
`combination_atc` / `active_identity` / `active_atc` fields never appear on any outward
surface. This public repository is one: its schemas, examples, SDK sources, docs and the
Postman collection ship to npm, PyPI, NuGet and the docs site.

Stdlib only. The patterns are NOT written here: they are read from
`scripts/protected-identifier-patterns.json`, a vendored copy of SafeRx-MIS's generated
`contracts/generated/protected-identifier-patterns.json` (rendered from its
`response-sanitization-policy.yaml`). Refresh the copy whenever the MIS policy changes.

    python scripts/scan_licensed_identifiers.py [--strict]

`--strict` also reports ATC class codes (levels 3-4, e.g. N02BE), which the MIS gateway never
redacts but its tests and scanners detect.

Prints `path:line: finding` and exits 1 on any finding, 0 when clean.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "scripts" / "protected-identifier-patterns.json"

# What ships: API schemas, SDK sources, examples, docs and the Postman collection.
SCAN_ROOTS = ("openapi", "packages", "examples", "fern", "postman")
SCAN_FILES = ("README.md", "CHANGELOG.md", "llms.txt", "SECURITY.md", "CITATION.cff")
# `.ts` also covers `.d.ts` declaration files (Path.suffix is the last dot).
TEXT_SUFFIXES = {
    ".json", ".yaml", ".yml", ".md", ".mdx", ".txt", ".py", ".ts", ".cs", ".csproj", ".toml", ".cff",
    ".js", ".mjs", ".cjs", ".html", ".svg", ".csv", ".nuspec",
}
# Dependency trees and caches are not published. `dist` IS scanned: the built TypeScript output
# ships to npm. C# `bin`/`obj` hold DLLs the text scan cannot read; the MIS operator tool
# `tools/scan_published_artifacts.py` scans the published .nupkg bytes.
SKIP_DIRS = {"node_modules", "bin", "obj", "__pycache__", ".pytest_cache", "generated"}

_policy = json.loads(POLICY.read_text(encoding="utf-8"))
if _policy["value_boundary"] != "non_alphanumeric":
    raise SystemExit(f"unsupported value_boundary {_policy['value_boundary']!r}")
_EXACT_KEYS = frozenset(_policy["exact_keys"])
_KEY_PATTERNS = [re.compile(p) for p in _policy["key_patterns"]]
_HYGIENE = [re.compile(p) for p in _policy["hygiene_key_patterns"]]
# A value pattern matches only as a whole token (start/end or a non-alphanumeric delimiter).
_VALUE = re.compile("(?<![A-Za-z0-9])(?:" + "|".join(_policy["value_patterns"]) + ")(?![A-Za-z0-9])")
_AUDIT_VALUE = re.compile("(?<![A-Za-z0-9])(?:" + "|".join(_policy["audit_value_patterns"]) + ")(?![A-Za-z0-9])")
# A JSON/YAML/source key as written: `"key":`, `key:` or `key =`.
_KEY = re.compile(r"""["']?([A-Za-z_][\w.-]*)["']?\s*[:=]""")


def is_licensed_identifier_key(key: str) -> bool:
    """True for a protected licensed/source identifier name. Generic hygiene names (`token`,
    `secret`) are ignored: an SDK legitimately handles API tokens."""
    forbidden = key in _EXACT_KEYS or any(p.search(key) for p in _KEY_PATTERNS)
    return forbidden and not any(p.search(key) for p in _HYGIENE)


def published_files() -> list[Path]:
    """Every text file under the scan roots (plus the top-level docs) that ships."""
    files = [ROOT / name for name in SCAN_FILES if (ROOT / name).is_file()]
    for root in SCAN_ROOTS:
        files += [
            path
            for path in sorted((ROOT / root).rglob("*"))
            if path.is_file() and path.suffix in TEXT_SUFFIXES and not SKIP_DIRS & set(path.relative_to(ROOT).parts)
        ]
    return files


def scan_file(path: Path, strict: bool = False) -> list[str]:
    """`path:line: finding` lines for one file; ``strict`` adds the audit (ATC class) patterns."""
    found: list[str] = []
    for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        where = f"{path.relative_to(ROOT).as_posix()}:{number}"
        tokens = _VALUE.findall(line) + (_AUDIT_VALUE.findall(line) if strict else [])
        found += [f"{where}: value {token}" for token in tokens]
        found += [f"{where}: key {key}" for key in _KEY.findall(line) if is_licensed_identifier_key(key)]
    return found


def main() -> int:
    """Scan everything that ships; exit 1 when anything is found."""
    strict = "--strict" in sys.argv[1:]
    # The release log records which policy version this scan used.
    print(f"policy_sha256 {_policy['policy_sha256']}")
    findings = [line for path in published_files() for line in scan_file(path, strict)]
    for line in findings:
        print(line)
    if findings:
        print(f"{len(findings)} licensed identifier finding(s) in published content", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
