"""Command line: python -m backend.app.cli <seed | import DIR | reset-demo | reset-customer PHONE | replay FILE>."""
import argparse
import json
import sys
from pathlib import Path

from backend.app.db import init_db
from backend.app.importer import loader


def _print(reports: list) -> int:
    for r in reports:
        print(f"{r.kind:<14} {r.filename:<24} ok={r.rows_ok} errors={r.rows_err}")
        for e in r.errors:
            print(f"    row {e['row']}: {e['error']}")
    return 1 if any(r.rows_err for r in reports) else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m backend.app.cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_seed = sub.add_parser("seed", help="load seed/ files if the catalog is empty")
    p_seed.add_argument("--force", action="store_true", help="import even if data exists")
    p_imp = sub.add_parser("import", help="import products/stock/prices/customers/order_history from DIR")
    p_imp.add_argument("dir", type=Path)
    p_imp.add_argument("--json", action="store_true", help="print the report as JSON")
    sub.add_parser("reset-demo", help="wipe the database and reload seed/ files")
    p_rc = sub.add_parser("reset-customer", help="clear one customer's orders/chat and reload them from seed/")
    p_rc.add_argument("phone")
    p_rp = sub.add_parser("replay", help="send a seed/practice/*.jsonl file through the running app's /sim chat")
    p_rp.add_argument("file", type=Path)
    p_rp.add_argument("--base", default="http://127.0.0.1:8000", help="running app (must be localhost)")
    p_rp.add_argument("--no-wait", action="store_true", help="ignore delay_s")
    args = parser.parse_args(argv)

    init_db()
    if args.cmd == "seed":
        reports = loader.seed(force=args.force)
        if not reports:
            print("catalog already loaded; use --force or reset-demo")
        return _print(reports)
    if args.cmd == "import":
        if not args.dir.is_dir():
            print(f"not a directory: {args.dir}", file=sys.stderr)
            return 2
        reports = loader.import_dir(args.dir)
        if args.json:
            print(json.dumps([r.to_dict() for r in reports], ensure_ascii=False, indent=2))
            return 1 if any(r.rows_err for r in reports) else 0
        if not reports:
            print("no importable files found (products/stock/prices/customers/order_history .csv/.xlsx/.json)")
        return _print(reports)
    if args.cmd == "reset-demo":
        return _print(loader.reset_demo())
    if args.cmd == "reset-customer":
        return _print(loader.reset_customer(args.phone))
    if args.cmd == "replay":
        import httpx

        from backend.app.replay import replay

        with httpx.Client(base_url=args.base, timeout=120) as client:
            return 1 if replay(args.file, client, sleep=not args.no_wait) else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
