"""CLI.

python -m macro report   [--out reports/latest.md]   write the markdown report
python -m macro snapshot [--out web/data/dashboard.json]   write the JSON the static site reads
python -m macro summary                               print a short summary
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .report import render_markdown
from .service import dashboard


def main() -> None:
    p = argparse.ArgumentParser(description="Automated macro indicator analysis (FRED).")
    p.add_argument("command", choices=["report", "snapshot", "summary"])
    p.add_argument("--out", help="Output path")
    p.add_argument("--archive", action="store_true", help="Also write a dated copy next to --out (report only)")
    p.add_argument("--no-cache", action="store_true")
    a = p.parse_args()
    d = dashboard(use_cache=not a.no_cache)

    if a.command == "summary":
        r = d["regime"]
        print(f"As of {d['as_of']}: regime {r['name'] if r else 'n/a'}, recession risk {d['risk']['level']} "
              f"({d['risk']['flags']} triggered, {d['risk']['watch']} on watch)")
        for s in d["signals"]:
            print(f"  {s['name']:<42} {s['value']:>7} {'TRIGGERED' if s['triggered'] else 'watch' if s['watch'] else 'clear'}")
        return
    if a.command == "snapshot":
        out = Path(a.out or "web/data/dashboard.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        d = {**d, "generated": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        out.write_text(json.dumps(d, separators=(",", ":")))
        print(f"Wrote {out}")
        return
    md = render_markdown(d)
    out = Path(a.out or "reports/latest.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md)
    print(f"Wrote {out}")
    if a.archive:
        dated = out.parent / f"{datetime.now(timezone.utc):%Y-%m-%d}.md"
        dated.write_text(md)
        print(f"Wrote {dated}")


if __name__ == "__main__":
    main()
