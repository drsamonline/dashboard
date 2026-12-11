#!/usr/bin/env python3
"""loc-metrics.py — real lines of code per repo, from tokei, for the dashboard and registry.

WHY THIS EXISTS. Every "language" figure the fleet publishes today comes from the GitHub
languages API, which returns **bytes per language**, not lines and not code. A repo that is
90% JSON fixtures looks like a JSON project; a repo that is 200 lines of dense Rust and 2 MB
of docs looks like a docs project. tokei counts files, lines, code, comments and blanks per
language, which is the number a reader thinks they are getting.

WHY IT IS A SEPARATE SCRIPT AND NOT PART OF drsoam.py. drsoam.py is a GitHub-API-only
generator: it never clones anything, which is why it is fast and runs on a schedule. tokei
needs the files. Keeping the clone-and-count step separate means the weekly refresh cannot be
broken by it, and a failed clone run leaves yesterday's metrics in place instead of blanking
them.

    python tools/loc-metrics.py --repos-file repos.txt --out loc.json
    python tools/loc-metrics.py --clone-dir /tmp/clones --out loc.json
    python tools/loc-metrics.py --repos-file repos.txt --limit 5 --keep   # smoke test

Inputs, in order of preference:
  --clone-dir DIR   already-cloned repos, one directory per repo (fastest, used by CI cache)
  --repos-file F    one "owner/name" per line; each is shallow-cloned into a temp dir
  --repos owner/n1,owner/n2

Output shape (loc.json):
    {"generated": "...", "tokei": "12.1.2", "repos": [{repo, files, lines, code, comments,
      blanks, languages: {Rust: {code: n}, ...}, bytes_hint: ...}], "totals": {...}}

Exit codes: 0 ok · 2 bad input · 3 tokei missing.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

TOKEI_MIN = (12, 0)


def tokei() -> str:
    exe = shutil.which("tokei") or shutil.which("tokei.exe")
    if not exe:
        print("tokei is not on PATH. It is one static binary:\n"
              "  github.com/XAMPPRocky/tokei/releases\n"
              "On a runner: cargo install tokei --locked, or download the release tarball.",
              file=sys.stderr)
        raise SystemExit(3)
    return exe


def version_of(exe: str) -> str:
    out = subprocess.run([exe, "--version"], capture_output=True, text=True)
    first = (out.stdout or "").strip().splitlines()[0] if out.stdout else "tokei"
    # "tokei 12.1.2 compiled with serialization support: json, cbor, yaml" -> "tokei 12.1.2"
    return " ".join(first.split()[:2])


def count(exe: str, path: Path) -> dict:
    """tokei --output json for one tree, flattened to the numbers a dashboard shows."""
    proc = subprocess.run([exe, "--output", "json", "--hidden", "--no-ignore", str(path)],
                          capture_output=True, text=True, timeout=900)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "tokei failed").strip()[:300])
    raw = json.loads(proc.stdout or "{}")
    # tokei 12.x emits, per language and for "Total":
    #   {"blanks": n, "code": n, "comments": n, "reports": [...], "children": {...},
    #    "inaccurate": bool}
    # There is no "files" and no "lines" field: files is len(reports), and lines is the sum
    # of the three counts. Counting files as 0 because the key is absent is exactly the kind
    # of quiet zero this script exists to avoid.
    langs = {}
    for lang, data in raw.items():
        if lang == "Total" or not isinstance(data, dict):
            continue
        code = data.get("code", 0)
        if not code:
            continue
        reports = data.get("reports") or []
        langs[lang] = {
            "files": len(reports),
            "code": code,
            "comments": data.get("comments", 0),
            "blanks": data.get("blanks", 0),
            "lines": code + data.get("comments", 0) + data.get("blanks", 0),
        }
    total = raw.get("Total") or {}
    code = total.get("code", sum(v["code"] for v in langs.values()))
    comments = total.get("comments", sum(v["comments"] for v in langs.values()))
    blanks = total.get("blanks", sum(v["blanks"] for v in langs.values()))
    files = sum(v["files"] for v in langs.values())
    return {
        "files": files,
        "lines": code + comments + blanks,
        "code": code,
        "comments": comments,
        "blanks": blanks,
        # Every language, not the top six. A consumer that sums this file must get the
        # same total the file reports; truncating here made the profile card's figure
        # disagree with totals.code by ~700 lines and nothing said so.
        "languages": dict(sorted(langs.items(), key=lambda kv: -kv[1]["code"])),
    }


def clone(repo: str, into: Path) -> Path:
    dest = into / repo.split("/")[-1]
    if dest.exists():
        shutil.rmtree(dest)
    subprocess.run(["git", "clone", "--depth", "1", "--quiet",
                    f"https://github.com/{repo}.git", str(dest)],
                   check=True, timeout=600,
                   env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    return dest


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Real LOC per repo via tokei.")
    ap.add_argument("--repos-file", default="")
    ap.add_argument("--repos", default="")
    ap.add_argument("--clone-dir", default="")
    ap.add_argument("--out", default="loc.json")
    ap.add_argument("--limit", type=int, default=0, help="only the first N repos (smoke test)")
    ap.add_argument("--keep", action="store_true", help="keep the clones (debugging)")
    a = ap.parse_args(argv)

    exe = tokei()
    ver = version_of(exe)
    repos: list[str] = []
    if a.repos_file:
        repos += [l.strip() for l in Path(a.repos_file).read_text().splitlines()
                  if l.strip() and not l.strip().startswith("#")]
    if a.repos:
        repos += [r.strip() for r in a.repos.split(",") if r.strip()]
    if a.limit:
        repos = repos[: a.limit]

    workdir = Path(a.clone_dir).resolve() if a.clone_dir else None
    tmp = None
    if not workdir:
        tmp = Path(tempfile.mkdtemp(prefix="loc-"))
        workdir = tmp
        if not repos:
            print("give --repos-file, --repos or --clone-dir", file=sys.stderr)
            return 2

    results, failed = [], []
    entries = ([p for p in sorted(workdir.iterdir()) if p.is_dir()]
               if a.clone_dir else [None] * len(repos))
    for i, entry in enumerate(entries):
        if entry is not None:
            path, name = entry, entry.name
        else:
            name = repos[i].split("/")[-1]
            try:
                path = clone(repos[i], workdir)
            except Exception as exc:  # noqa: BLE001 - one bad repo must not stop the run
                failed.append({"repo": repos[i], "error": str(exc)[:200]})
                print(f"  clone failed  {repos[i]}: {exc}", file=sys.stderr)
                continue
        try:
            data = count(exe, path)
        except Exception as exc:  # noqa: BLE001
            failed.append({"repo": name, "error": str(exc)[:200]})
            print(f"  count failed  {name}: {exc}", file=sys.stderr)
            continue
        data["repo"] = name
        results.append(data)
        print(f"  {name:28s} {data['code']:>9,} code  {data['files']:>5} files")

    totals = {k: sum(r[k] for r in results) for k in ("files", "lines", "code", "comments", "blanks")}
    out = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tokei": ver,
        "note": ("Real lines from tokei. The GitHub languages API returns BYTES per language; "
                 "this is files/lines/code/comments/blanks, which is what a reader assumes a "
                 "language figure means."),
        "repos": sorted(results, key=lambda r: -r["code"]),
        "totals": totals,
        "failed": failed,
    }
    Path(a.out).write_text(json.dumps(out, indent=2) + "\n")
    print(f"\n{len(results)} repos, {totals['code']:,} lines of code -> {a.out}")
    if failed:
        print(f"{len(failed)} failed (listed in the output, not silently dropped)", file=sys.stderr)
    if tmp and not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    elif tmp:
        print(f"clones kept at {tmp}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
