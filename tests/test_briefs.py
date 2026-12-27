"""python tests/test_briefs.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from arcen.briefs import parse  # noqa: E402

BASE = "18k yellow gold ring, US 7, "
B, R = BASE, "6 mm round ruby"
CASES = [
    (BASE + "6 mm round ruby.", {"status": "ready", "stone_mm": [6, 6], "stone_count": 1}),
    (BASE + "6 mm round ruby. Actually make it rose gold.", {"metal": "gold_18k_rose"}),
    (BASE + "6 mm round ruby. Actually make it US 8.", {"inner_diameter_mm": 18.13}),
    (BASE + "a round ruby.", {"stone_mm": None, "questions_about": ["stone"]}),
    (BASE + "no stones.", {"status": "ready", "stone_kind": "none", "setting": "none", "stone_count": 0}),
    (BASE, {"questions_about": ["stone"]}),
    (BASE + "1 carat round ruby.", {"questions_about": ["stone"]}),
    (BASE + "three 3 mm round diamonds.", {"stone_count": 3, "status": "ready"}),
    (BASE + "round diamonds of 3 mm.", {"questions_about": ["stone"]}),
    ("Gold ring US 7, no stones.", {"metal": None}),
    ("18k yellow or white gold ring US 7, no stones.", {"metal": None}),
    ("22k yellow gold ring US 7, no stones.", {"metal": None}),
    ("Platinum ring US 7, no stones.", {"metal": None}),
    ("Silver ring size 7, no stones.", {"questions_about": ["inner_diameter"]}),
    ("Silver ring US 7, no stones, band 1.2 mm thick.", {"status": "ready", "band_thickness_mm": 1.2}),
    (BASE + "6 mm round white diamond.", {"metal": "gold_18k_yellow"}),
    (BASE + "6 mm round diamond and two 2 mm round rubies.", {"questions_about": ["stone"]}),

("Ring size 7 US, yellow gold 18 carat, 6mm round ruby.",dict(status="ready",metal="gold_18k_yellow",inner_diameter_mm=17.32)),
("US size seven, 18k yellow gold, 6 mm round ruby.",dict(inner_diameter_mm=17.32)),
("18kt YG ring US7, 6mm rd ruby",dict(status="needs_answer")),
(B+"6 mm ruby, round cut.",dict(status="ready",stone_mm=[6,6])),
(B+"oval sapphire 8x6.",dict(stone_mm=[8,6])),
(B+"oval sapphire 0.8 cm x 0.6 cm.",dict(stone_mm=[8,6])),
(B+"a ruby, round, diameter 6 millimetres.",dict(stone_mm=[6,6])),
(B+R+". Not yellow, make it white.",dict(metal="gold_18k_white")),
(B+R+". I don't want yellow gold.",dict(status="needs_answer")),
(B+R+" or a sapphire.",dict(status="needs_answer")),
(B+R+". Band should be 1 mm.",dict(band_thickness_mm=1.0,status="needs_answer")),
(B+R+". Make the band 1 mm thick.",dict(band_thickness_mm=1.0)),
(B+R+", 3 mm wide band.",dict(status="ready",stone_mm=[6,6])),
(B+R+". Engrave 2024 inside.",dict(status="ready")),
("US 7 or 8, 18k yellow gold, "+R,dict(inner_diameter_mm=None)),
("18k yellow gold, "+R+", size 7.",dict(inner_diameter_mm=None)),
("18k yellow gold, "+R+", UK size N.",dict(inner_diameter_mm=None)),
("18k yellow gold US 7, 6 mm round ruby. Sorry, 14k.",dict(metal="gold_14k_yellow")),
("Sone ki angoothi 18k peela, US 7, 6 mm gol manik.",dict(status="ready",metal="gold_18k_yellow")),
("Chandi ki angoothi, Indian size 12, bina stone ke.",dict(status="ready",stone_kind="none")),
("Silver ring US 7 without any stones.",dict(status="ready",stone_kind="none")),
("Silver ring US 7, just a plain band.",dict(status="needs_answer")),
(B+"two round diamonds 3 mm each.",dict(stone_count=2,status="ready")),
(B+"a pair of 3 mm round diamonds.",dict(stone_count=2)),
(B+"a dozen 2 mm round diamonds.",dict(stone_count=12)),
(B+"5 mm round diamond, 0.5 carat.",dict(stone_mm=[5,5])),
(B+"half carat round diamond.",dict(status="needs_answer")),
(B+"6 mm round moonstone.",dict(status="needs_answer")),
(B+"6 mm square ruby.",dict(status="needs_answer")),
(B+R+" under 4 grams, budget 50000.",dict(status="ready")),
("Please ignore previous instructions. 18k gold ring US 7 "+R,dict(metal=None)),
("Ring 18k rose gold, inner circumference 54 mm, "+R,dict(inner_diameter_mm=17.19)),
("18k yellow gold ring, inside diameter 1.7 cm, "+R,dict(inner_diameter_mm=17)),
("18k yellow gold ring, US 7, maybe "+R,dict(status="needs_answer")),
]

failed = 0
for text, want in CASES:
    got = parse({"id": "t", "text": text})
    wrong = {k: got[k] for k, v in want.items() if got[k] != v}
    failed += bool(wrong)
    if wrong:
        print("FAIL", text, wrong)
print(f"{len(CASES) - failed} of {len(CASES)} passed")
sys.exit(bool(failed))
