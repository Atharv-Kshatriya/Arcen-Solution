"""Compares your results with known answers. Run it as often as you like.

    python check.py                     your files in results/ against data/answers_sample.json

The sample answers cover only a few items. We check the rest, and some inputs you have not seen, after you send your work.
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {"briefs": "briefs.json", "rings": "rings.json", "stones": "stones.json"}


def near(got, want, tol):
    return isinstance(got, (int, float)) and not isinstance(got, bool) and abs(got - want) <= tol


def brief_problems(got, want):
    out = []
    for key, value in want.items():
        mine = got.get(key, "(missing)")
        if key == "inner_diameter_mm" and value is not None:
            ok = near(mine, value, 0.05)
        elif key == "band_thickness_mm":
            ok = near(mine, value, 0.01)
        elif key == "stone_mm" and value is not None:
            ok = isinstance(mine, list) and len(mine) == 2 and all(near(m, v, 0.05) for m, v in zip(mine, value))
        elif key == "questions_about":
            ok = isinstance(mine, list) and sorted(mine) == value
        else:
            ok = mine == value
        if not ok:
            out.append(f"{key}: expected {value}, got {mine}")
    if not isinstance(got.get("sources"), dict):
        out.append("sources: missing")
    return out


def ring_problems(got, want):
    out = []
    for key in ("is_ring", "closed"):
        if got.get(key) != want[key]:
            out.append(f"{key}: expected {want[key]}, got {got.get(key)}")
    for key, tol in (("inner_diameter_mm", 0.05), ("weight_g_18k_yellow", 0.02 * (want["weight_g_18k_yellow"] or 1))):
        value, mine = want[key], got.get(key)
        if (mine is not None) if value is None else not near(mine, value, tol):
            out.append(f"{key}: expected {value}, got {mine}")
    if (not want["is_ring"] or not want["closed"]) and not got.get("reason"):
        out.append("reason: missing")
    return out


def stone_problems(got, want):
    if got.get("status") == "refused":
        if want["status"] == "refused" or want.get("refusal_also_ok"):
            return [] if got.get("reason") else ["reason: missing"]
        return ["refused a photo that can be measured"]
    if want["status"] == "refused":
        return ["gave sizes for a photo that cannot be measured"]
    mine = sorted(got.get("stones", []), key=lambda s: (-s["length_mm"], -s["width_mm"]))
    if len(mine) != len(want["stones"]):
        return [f"expected {len(want['stones'])} stones, got {len(mine)}"]
    out = []
    for m, w in zip(mine, want["stones"]):
        if not (near(m["length_mm"], w["length_mm"], 0.3) and near(m["width_mm"], w["width_mm"], 0.3)):
            out.append(f"expected {w['length_mm']} x {w['width_mm']} mm, got {m['length_mm']} x {m['width_mm']}")
        if m.get("cut") != w["cut"]:
            out.append(f"{w['length_mm']} x {w['width_mm']} mm stone: expected cut {w['cut']}, got {m.get('cut')}")
    return out


COMPARE = {"briefs": brief_problems, "rings": ring_problems, "stones": stone_problems}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(HERE / "results"))
    ap.add_argument("--answers", default=str(HERE / "data" / "answers_sample.json"))
    a = ap.parse_args()
    answers = json.loads(Path(a.answers).read_text(encoding="utf-8"))
    for part, wanted in answers.items():
        path = Path(a.results) / FILES[part]
        if not path.exists():
            print(f"{part}: no {path.name} (not done yet)")
            continue
        results = {r["id"]: r for r in json.loads(path.read_text(encoding="utf-8"))}
        good = 0
        for name, want in wanted.items():
            try:
                problems = COMPARE[part](results[name], want) if name in results else ["no result"]
            except (KeyError, TypeError, AttributeError) as error:
                problems = [f"wrong format: {error!r}"]
            good += not problems
            print(f"  {'ok  ' if not problems else 'FAIL'} {name}" + "".join(f"\n         {p}" for p in problems))
        print(f"{part}: {good} of {len(wanted)} correct\n")


if __name__ == "__main__":
    main()
