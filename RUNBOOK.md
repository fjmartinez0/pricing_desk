# Runbook

## Where to look
- Today's log: `logs/YYYY-MM-DD.log` (each run starts with `######## run …`).
- What the merge accepted or rejected: `.run/merge_<run>.json`; what the agent proposed: `proposals/<run>.*.json`.
- Every external check: `data/checks.jsonl` (`grep '"ok": false' data/checks.jsonl | tail`).

## Alerts on the iPhone
| Title | Meaning | What to do |
|---|---|---|
| `<Company> +20%` / `N market-leader price changes` | New changes from market leaders or watchlist companies | Tap to read |
| `Edition 2026-Wnn published` | Tuesday 19:00 edition is live (D49) | Tap to read |
| `Pricing Desk: N problems` | Something needs attention; the list says which step | See below |
| `Pricing Desk problem: Run … stopped at: …` | A step failed; nothing was published | Read the log; fix; `PD_LOG_TO_TERMINAL=1 bash scripts/run_daily.sh` |
| `Pricing Desk: Mac mini silent` | No run in 36 hours (from GitHub) | Power, login, network; `launchctl print gui/$(id -u)/com.fmz.pricing_desk` |

Common problems:
- **`<Company>: 4 failed captures in a row`**: the page moved or blocks us. Open the URL; fix with
  `pdpy scripts/add_company.py --slug <slug> --url <new url>`, or `--browser` if it needs JavaScript,
  or `--status paused`.
- **`robots.txt blocks …`**: the site forbids automated access. Leave it blocked (principle 7).
- **`Only N of M pricing pages captured`**: network or site outage; usually fixes itself.
- **`Agent wrote no change proposal`**: Claude failed or hit limits. The changes stay in
  `data/backlog.json` and are retried; check `claude auth status` if it repeats.
- **`Edition not published: …`**: retried every run until it succeeds; the reason says which check failed.
- **`PricingSaaS reported a … at <Company> (week); published as a reported record.`** We capture that company
  and our own record didn't come. The rest of the alert says which case (D58):
  - **"Our capture saw the page change on <date> but the change agent judged it <kind> (…)"**: we saw it and
    dropped it. Compare the PricingSaaS diff page (link on the record) with our snapshots in
    `data/snapshots/<slug>/`. If PricingSaaS is right, the record stays; note the case so the change prompt
    can be tightened (`agent/changes_prompt.md`, "Before you choose noise…"). If we were right, remove it:
    `pdpy scripts/remove_record.py <id> --why "…"`.
  - **"Our capture saw no change on <url>"**: PricingSaaS may read another page or a test variant, or we
    miss it: wrong URL (`--url`), prices rendered by JavaScript (`--browser`), or an `ignore_patterns` entry.
    If our page shows the claim is wrong (Raycast, Nov 2026), remove the record the same way.
- **Duplicate cards** (the same change in two weeks): `pdpy scripts/remove_record.py <id of the reported one>
  --why "duplicate of <our id>"`, then validate, commit, push.
- **`pricingsaas.com robots.txt blocks our user agent`**: PricingSaaS reading stops; our own captures go on.
- **`PricingSaaS briefings not read …`**: the browser failed on `/news`; the first page is read without it.
- **`validate` failure**: the run's changes are stashed (`git stash list`), nothing is published.
  Inspect with `git stash show -p stash@{0}`; drop it with `git stash drop` once understood.

## PricingSaaS reports (hybrid)
- Queue and outcomes: `data/reports.json` (`todo` → `decided` → `done`, with `outcome`):
  `pdpy -c "import json,collections;r=json.load(open('data/reports.json'))['reports'];print(collections.Counter(x['status'] for x in r))"`
- Backfill or re-read weekly reviews: `pdpy scripts/pricingsaas_capture.py --review 2026-W35 2026-W36 --max-fetches 400`,
  then let the next runs decide (40 reports per run), or start one now with `bash scripts/install_mac.sh --run-now`.
- See what would be fetched: `pdpy scripts/pricingsaas_capture.py --dry-run`.

## Everyday tasks
- **Add or fix a company:** `pdpy scripts/add_company.py …` (see `--help`), then commit and push, or
  wait for the next run to commit it.
- **Change a rule:** edit `scripts/common.py` (enums, keep rule, thresholds), add a test in
  `tests/test_pipeline.py`, run `pdpy -m unittest discover -s tests -v`, commit.
- **Edit the agent's instructions:** `agent/*.md`. News sources: `agent/sources.json`.
- **Fix a published record by hand:** edit `data/desk.json`, run `pdpy scripts/validate.py`, commit, push.
  Records are append-only by convention: correct fields, don't delete records.
- **Preview the page:** `pdpy scripts/build_site.py --out preview.html && open preview.html`.
- **Pause everything:** `launchctl bootout gui/$(id -u)/com.fmz.pricing_desk`; resume with `bash scripts/install_mac.sh`.
- **Update the dashboard design:** edit `site/template.html` only; keep the single `__PD_DATA__` placeholder.

## A run stopped at merge
The merge leaves `data/backlog.json` and `data/reports.json` as they were, so the next run decides those items
again. Once the cause is fixed, recover what the failed run had decided (its proposal files stay in `proposals/`):
`pdpy scripts/apply_proposals.py --run 2026-10-28T07 --recover`, then `pdpy scripts/validate.py`, commit and push.
Lines saying "unknown or already decided report_id" are expected: later runs decided those reports again.

## Edition archive and catch-up editions (D56)
- Once, after installing D56: `pdpy scripts/restore_editions.py` (puts editions 42–46 back from git), then
  `pdpy scripts/validate.py`, commit, push.
- Runs with no edition due write one catch-up edition (log: "edition catch-up for 2026-Wnn"). A rejected one is
  logged and tried once more; then **`Catch-up edition 2026-Wnn skipped after 2 tries: …`**, usually because too
  few old stories were found. To retry, delete that week from `data/edition_backfill.json`. To rewrite a week
  again, add it to `EDITION_BACKFILL` in `common.py`.

## Email: "Run failed: publish" (D59)
The Mac's run is fine; GitHub couldn't publish the page, so the site shows the previous data. Open the run
(link in the email, or Actions → publish). If the failed job is **deploy** after one retry, tap
**⋯ → Re-run all jobs**; the next run's push publishes anyway. If the failed job is **build**, the step
name says why (Validate, Unit tests, Build page): that is ours to fix.

## Alert: "Pricing Desk: Mac mini silent" (D57)
A scheduled run (07:00 or 19:00) had 3 hours to finish and didn't. The alert names it. On the Mac mini:
```
launchctl list | grep pricing_desk
```
- **A number in the first column** (e.g. `49880  0  com.fmz.pricing_desk`): a run is still going and launchd
  skips the next ones. See where it is (`tail -25 logs/<newest>.log`, `ps -ax -o pid,etime,command | grep -E
  'run_daily|capture|claude|chrom'`), then stop it and start a fresh run:
  ```
  kill -TERM -- -<that number>
  sleep 5; rm -rf .run/lock
  git status --short | grep -v '^?? data/snapshots/' | head
  git clean -fdq -- data/snapshots && git checkout -- data/checks.jsonl
  bash scripts/install_mac.sh --run-now
  ```
  If `git status` shows other files than snapshots and `data/checks.jsonl`, stop and look before running.
- **`-` in the first column:** nothing is running; check power, login and network, then `--run-now`.
- Since D57 every waiting step has a time limit, so a stuck run should stop by itself and alert
  ("Run … stopped at: capture (stopped after 90 min…)" or "Agent task … stopped after 45 min").

## Alert: "The page has N JavaScript error(s)"
`scripts/check_page.py` found a record or view the page can't draw; everything after it on the page stays empty.
The data is published and safe. Run `pdpy scripts/check_page.py` to see which tab/period fails, and send the
`page error:` lines with the record id to fix the template.

## Alert: "Claude login on the Mac mini has expired"
In Terminal: `claude`, then `/login` (finish in the browser), then `/exit`. Check with
`claude -p "say ok" --model sonnet`. Nothing is lost: queued changes and reports are decided on the next run;
to catch up at once, `bash scripts/install_mac.sh --run-now` (outside 06:55–07:15 and 18:55–19:15).

