#!/usr/bin/env python3
"""Verify the delivered payload; read-only, no network, approvals, or generation."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    root = args.root.resolve()
    manifest_path = root / 'CODEX_PACKAGE_MANIFEST.json'
    if not manifest_path.is_file():
        print('FAIL: CODEX_PACKAGE_MANIFEST.json is missing', file=sys.stderr)
        return 2
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    failures = []
    seen = set()
    for row in manifest['files']:
        rel = row['path']
        path = (root / rel).resolve()
        if rel in seen or not path.is_relative_to(root) or Path(rel).is_absolute():
            failures.append({'path': rel, 'reason': 'invalid or duplicate path'})
            continue
        seen.add(rel)
        if not path.is_file():
            failures.append({'path': rel, 'reason': 'missing'})
        elif path.stat().st_size != row['bytes'] or sha256(path) != row['sha256']:
            failures.append({'path': rel, 'reason': 'content differs from delivered version'})
    result = {
        'status': 'fail' if failures else 'pass',
        'checked_files': len(seen),
        'failures': failures,
        'scope': 'Exact delivered payload only. Intentional later edits require a new version; this is not visual QA or publication clearance.',
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == '__main__':
    raise SystemExit(main())
