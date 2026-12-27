"""python solve.py {briefs|rings|stones} SOURCE OUTPUT"""
import argparse
import importlib
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("part", choices=["briefs", "rings", "stones"])
    ap.add_argument("source")
    ap.add_argument("output")
    args = ap.parse_args()
    # Import only the part we need, so one part cannot break another.
    results = importlib.import_module(f"arcen.{args.part}").solve(Path(args.source))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
