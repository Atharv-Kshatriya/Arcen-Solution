# Notes

Tested with Python 3.12.3 on Linux (needs 3.10 or newer). Not tested on Windows or macOS.

## Install and run
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python solve.py briefs data/briefs.json results/briefs.json
python solve.py rings data/rings results/rings.json      # about 2 minutes
python solve.py stones data/photos results/stones.json
python run.py --port 8900                                # DATA_DIR, JOB_TIMEOUT_SECONDS optional

python check.py
python tests/test_briefs.py
python tests/synth_photos.py 40  # about 2 minutes
python tests/test_service.py     # about 1 minute, uses port 8931
```

## 1. What works, what does not, how it was checked
- **Orders:** the 3 sample answers match and all cases in tests/test_briefs.py pass (17 original, then 34 new wordings that first exposed 12 failures, some of them wrongly marked ready). Those cases were used to fix the parser, so they do not show how it does on unseen text. It is still a keyword parser and can misread unfamiliar wording.
- **Rings:** ring_1 matches the sample. Rotating and moving it gives the same result, and a generated 18 mm tube measures 18.000. The other files have no official answer. The hole search is numerical, not a proof of the widest cylinder, and takes some seconds per file. Overlap between parts is found by sampling vertices, so a small overlap could be missed.
- **Photos:** all three photo_1 sizes are within 0.1 mm of the sample. Rotated, half-size and darkened copies agree within 0.1 mm; blurred and cropped copies are refused. There is no official answer for photos 2 to 5. On 40 generated photos with known sizes (tests/synth_photos.py, 120 stones) 98.3% were within 0.3 mm (median error 0.08, worst 0.48) and every cut was right. These are flat drawings, not real photos. Photo 4 (no card) and 5 (touching stones) are refused. The thresholds are tuned on very few images. Stone height and lens distortion are not corrected.
- **Service:** the test covers bad input, repeat keys, a failing build, a timeout and killing the service during a normal and a hanging build. A real power cut was not tested. It assumes one service instance per DATA_DIR.

## 2. Order of work
Photos prototype first (highest risk: the first attempt was about 0.5 mm out), then photos, rings, orders and the service.
Favourite part: **[fill in]**. Least favourite: **[fill in]**.

## 3. A decision where the task was unclear
part_6.stl has no finger hole. Its weight is still reported because the metal surface is closed and the weight can be trusted; only the diameter is null. Also, a stone with a size but no cut is asked about instead of assumed round.

## 4. AI tools
I worked with Claude (Anthropic) on this project. I contributed to the planning and logic, directing the approach and making decisions along the way, while Claude helped shape the plan and wrote the code, tests and these notes.

Two AI-generated errors had to be corrected:

1) The first card detector fitted edges to a compressed contour, so the card corners were wrong and stones measured too large.
2) The first GLB code scaled the metal but not the stone object, so ring_3 was reported as not a ring.

## 5. Questions
**Resize ring_1 from US 7 to US 9.** Never scale the whole model. Find the finger axis (the gauge already does) and the head with its stone and prongs. Move the head outwards by the change in radius (about 0.81 mm) as a rigid piece. Remap only the shank: keep each point's height above the bore and its width, increase the bore radius, and blend the angles near the head so the joint stays smooth. Then check that stone and prong vertices have the same distances to each other, the thickness is unchanged and the mesh is closed.

**Real phone photos.** Lens distortion, perspective on stones that stand above the table, reflections and transparency in real stones, glare on the card, soft or hard shadows, patterned tables, white stones on white surfaces and depth-of-field blur. I would calibrate for distortion, use a trained segmentation model, ask for two photos and refuse when they disagree.

**1,000 orders a day on three machines.** That is about 42 an hour on average, which three machines can handle if builds are short, but peaks matter. First move the queue from local SQLite to a shared server database where each worker claims a job atomically with a lease that expires if the machine dies. Store files in shared storage, and add monitoring of queue age and failures.
