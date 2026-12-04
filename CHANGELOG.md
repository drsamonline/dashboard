# Changelog

## 1.0.6 — 2026-12-04

- **The refresh can publish again: the manifest is re-recorded for the two files the
  ideas-card fix rewrote.** `72ff95d` (1.0.5) regenerated `data.json` and its served copy
  `docs/play/data.json` but did not re-record them, so `MANIFEST.json` still named the
  previous blob (`a3576295` where the committed file is `03a67e1b`). `drsoam.py`'s gate is
  all-or-nothing: `publish_dashboard()` checks every file it will write before the first
  write, so one stale entry stopped `history.json`, `forks.json`, `community.json`,
  `traffic.json` and `data.json` from being written at all — every scheduled run since
  2026-12-03 died with `DEGRADED` and wrote nothing. Measured before and after with the
  producer's own gate: `manifest.py check` on the seven dashboard artifacts went from
  exit 3 (`committed-drift`) to exit 0, and a local `drsoam.py dashboard` went from
  "nothing was written this run" to writing all five files. No data changed in this
  commit; it is the manifest baseline only.

## 1.0.5 — 2026-12-03

- **The ideas card stops calling delivered ideas unbuilt.** It read "Ideas matched / planned —
  30 / 153" and the panel called the other 123 unbuilt. Nothing on the page knew about an idea that
  was built *into* another app, shipped inside an existing product, shipped as a utility or folded as
  a duplicate — none of those has a repository of its own, and the only reconciliation the page had
  was matching idea slugs against repository names. `forge/QUEUE/PLAN.json` has reported **0
  remaining** since 2026-11-26: 37 apps built, absorbing 56 more ideas, 40 shipped inside existing
  products, 14 already live as their own repository, 4 as utilities, 1 folded as a duplicate — 152 of
  152.

  `plan.json` is rebuilt from that plan of record: one row per idea with the state it reached, plus a
  `delivery` block. The card now reads **152 / 152 delivered**, the panel shows the breakdown and the
  queue's own remaining count, and `name_matched` is published as the cross-check it always was
  rather than as progress. `DATA_CONTRACTS.md` documents the new fields.

## 1.0.4 — 2026-11-20

- **The site root stops answering 404.** `docs/index.html` is now a redirect to `docs/play/`, and
  nothing else — no navigation, no content, `noindex`, canonical to the console. The 2026-11-06
  decision that the root should have no page was made to stop a sweep restoring a "missing
  landing"; what it actually produced was the owner landing on a 404 from GitHub's "Visit site"
  button, the deployments panel and old bookmarks, for a site that was working. `PAGES.json`
  records the new decision (`landing: docs/index.html`, the two root entries moved from `deleted`
  to `restored`), and `tests/structure.test.js` now asserts the redirect, the canonical, the
  noindex — and that the root never grows a nav, a heading or console markup of its own.

## 1.0.3 — 2026-11-20

- **A returning reader now gets the current page, not the one they cached.** `docs/play/sw.js`
  served the shell cache-first under a fixed cache name, so anyone who had opened the console
  once kept their old `index.html` — still linking `repo.html` — long after the fix had shipped
  and deployed. Navigations are network-first with the cache kept as the offline fallback, the
  cache name is bumped to `dc-v3` so existing copies are replaced, and only `res.ok` responses
  are stored (a 404 must not become the offline copy).

## 1.0.2 — 2026-11-20

- **Clicking a repository no longer lands on a 404.** The 2026-11-05 page audit deleted
  `repo.html`, `forks.html`, `network.html` and `people.html`, but the console kept linking
  all four: every repo row went to `repo.html?name=…`, every forked repo name to
  `forks.html?repo=…`, and the community panel still offered "Fork network" and "Opened by
  others". Repo and fork names now link the repository on GitHub, and the two dead
  navigation links are gone. Same failure as the service-worker shell in `docs/play/sw.js`:
  a page is deleted, something still points at it.
- **`tests/links.test.js` asserts it cannot happen a third time.** It reads every `href`/`src`
  in the published HTML — including the ones assembled inside inline scripts, which is the
  shape that broke — and fails if a relative link resolves to nothing or to a page
  `PAGES.json` lists as deleted. Wired into `npm test`.

## 1.0.1 — 2026-10-25

- **Licence: PolyForm Noncommercial 1.0.0.** Every repository now carries the canonical text
  from polyformproject.org with the Required Notice line, and the four places a repo states
  its licence agree: LICENSE, the SPDX headers, the README and package.json.
- **The public demo is the app.** A build now fails if `docs/play/index.html` is not the app,
  because a demo running older code is two code paths for one program.
