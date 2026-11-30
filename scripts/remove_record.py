"""Remove published change records by hand, with a reason (D58).

For a duplicate or a record found to be wrong. Removes each record from desk.json, drops its id from every
edition's patterns, stats findings and trends (current and archived), reranks its week, marks the PricingSaaS
report that created it (so it is never published again) and logs the removal in data/checks.jsonl.
Nothing else changes; run validate.py afterwards.

Usage: python3 scripts/remove_record.py ID [ID…] --why "duplicate of clueso-2026w47" [--dry-run]
"""
from __future__ import annotations

import argparse

from common import DESK, REPORTS, append_check, load_json, log, save_json
from desk import EDITION_TEXT, rerank


def scrub(holder: dict, gone: set[str]) -> None:
    """Drop removed ids from one edition's text; a pattern or finding left with no change goes too."""
    for section in ("patterns", "stats_analysis"):
        keep = []
        for item in holder.get(section, []):
            had = bool(item.get("ids"))
            item["ids"] = [i for i in item.get("ids", []) if i not in gone]
            if "points" in item:
                item["points"] = [p for p in item["points"] if p.get("id") not in gone]
            if (had and not item["ids"]) or ("points" in item and len(item["points"]) < 2):
                continue
            keep.append(item)
        holder[section] = keep
    for t in holder.get("news_trends", []):
        t["changes"] = [i for i in t.get("changes", []) if i not in gone]


def remove(desk: dict, reports: dict, ids: list[str], why: str, record_check: bool = True) -> list[str]:
    by_id = {c["id"]: c for c in desk["changes"]}
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise SystemExit(f"not a published record: {', '.join(missing)}")
    gone = set(ids)
    desk["changes"] = [c for c in desk["changes"] if c["id"] not in gone]
    scrub(desk, gone)
    for ed in (desk.get("editions") or {}).values():
        scrub(ed, gone)
    if desk.get("editions", {}).get(desk["current_week"]):
        cur = desk["editions"][desk["current_week"]]
        for k in EDITION_TEXT:
            cur[k] = desk[k]
    for w in {by_id[i]["week"] for i in ids}:
        rerank(desk, w)
    done = []
    for r in reports.get("reports", []):
        for i in ids:
            if i in str(r.get("outcome", "")).replace(",", " ").split():
                r["outcome"] = f"removed by hand ({i}): {why}"
    for i in ids:
        c = by_id[i]
        if record_check:
            append_check("removed", i, True, f"{c.get('src')}, {c['week']}: {why}")
        done.append(f"{i} ({c['week']}, {c.get('src')})")
    return done


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--why", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    desk, reports = load_json(DESK), load_json(REPORTS, {"reports": []})
    done = remove(desk, reports, args.ids, args.why, record_check=not args.dry_run)
    log("removed: " + "; ".join(done) + (" (dry run)" if args.dry_run else ""))
    if not args.dry_run:
        save_json(DESK, desk)
        save_json(REPORTS, reports)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
