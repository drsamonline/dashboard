# Lines of code — `tools/loc-metrics.py`

Every "language" figure the estate published before this came from the GitHub languages
API, which returns **bytes per language**. A repo that is 90% JSON fixtures reads as a JSON
project; 200 dense Rust lines beside 2 MB of docs read as a docs project. This counts what a
reader assumes a language figure means: files, lines, code, comments, blanks.

```sh
# everything, cloned shallow into a temp dir
python3 tools/loc-metrics.py --repos-file repos.txt --out loc.json

# against clones you already have (fastest; this is how it was verified)
python3 tools/loc-metrics.py --clone-dir /path/to/clones --out loc.json

# a smoke test
python3 tools/loc-metrics.py --repos drsamonline/CLDR,drsamonline/kosh --out /tmp/loc.json
```

Runs weekly as `.github/workflows/loc.yml`, in its own job. `refresh.yml` stays API-only and
fast; a clone failure here cannot blank the dashboard, it leaves the last good `loc.json` in
place.

## What it does not count

`collection1` (27,543 files of upstream third-party source), `dumps-*` (backup payloads) and
the `GAMEASSETS*` repos are excluded. A total that includes them describes vendored code, not
the estate. The exclusion list lives in the workflow beside the reason for it.

## Verified

Run on 2026-12-11 with tokei 12.1.2 against 13 local clones and against freshly shallow-cloned
repos, to prove both paths:

| repo | code | files |
|---|---:|---:|
| dashboard | 48,197 | 44 |
| forge | 26,928 | — |
| GENTOOL | 18,232 | — |
| lexora | 67,570 | 150 |
| CLDR | 4,132 | 27 |

Two defects the first run exposed, both fixed: tokei 12.x emits no `files` and no `lines`
field (files is `len(reports)`, lines is code+comments+blanks), so the first table said
"0 files" for every repo; and `--version` prints a compile-features tail that ended up in the
artifact as the tool version.
