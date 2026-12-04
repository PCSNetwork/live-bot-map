# PCS Network · Live Bot Map

An animated, read-only map of every PCS Network bot, grouped by role, with a live
activity ticker, search, a constellation view and a card list.

**Privacy:** the public feed holds only bot names, cluster/role names, times,
counts, status words and activity labels from a fixed allowlist
(`scripts/feed_schema.py`). Message text, prompts, URLs, paths, args, emails and
secrets are never read into the feed, and the validator fails closed: a feed that
breaks any rule is not written or published. Pages carry `noindex` and
`robots.txt` disallows crawling.

## Layout
- `clusters.json` – cluster names/colors and 8-char bot id prefixes; unmapped bots fall into **Other / unsorted**.
- `projects.json`, `published_projects.json` – projects (none published).
- `scripts/generate.py` – builds `status.json` (names + timestamps only) into the state dir.
- `scripts/feed_schema.py` – fail-closed validator.
- `scripts/publish_github.py` – updates `status.json` on the `gh-pages` branch via the GitHub contents API.
- `refresh.sh` – one-shot: regenerate → validate → publish (skips if unchanged and published < 10 min ago).
- `scripts/predeploy_check.sh` – gate run before any deploy.
- `scripts/deploy_site.sh` – pushes source to `main`, built site to `gh-pages`, enables Pages.
- `scripts/seed_published_projects.py` – manage the published-projects allowlist.
- `public/` – static site (`index.html` map, `constellation.html`, `list.html`, `config.js`).
- `tests/fixtures/` – fixture agents/index with leak canaries and bad feeds.

## Hosting
GitHub Pages serves the `gh-pages` branch. Times display in Mountain Time (America/Denver).
Refresh needs `BOT_MAP_GITHUB_TOKEN` (fine-grained, this repo only, Contents: read & write).
