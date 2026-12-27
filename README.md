# ARCEN test project

ARCEN is a jewellery design platform. A customer describes a piece, and the software turns it into a 3D model that a
workshop can cast in metal. A wrong number costs real gold, so **we prefer "I don't know, please ask" to a confident
guess.** Keep that in mind in every part.

## How it works

- **Time:** 6 hours at most, within 3 days. Stop at 6 hours even if it is not finished, and tell us what is missing.
- **Everyone gets this same project: four small programs and a page or two of notes.** Do the parts in any order. All four
  count the same.
- **You may not finish everything, and that is fine.** One part that works and is honest about its limits is worth more
  than four that only look finished.
- **AI tools are allowed**, and so is any library. You must be able to explain and change every line: in the interview
  we ask you to change your own code live.
- **Work alone**, and do not share your work with anyone before you submit it.
- Everything here is made up. No customer data is in it. We use your work only to assess you, not in our product.

## How to submit

**Publish your project in a public GitHub repository and send us the link.** We clone it and test it.

1. Keep the repository private while you work, and commit as you go. Make it **public when you submit**, at the end of
   your 3 days at the latest.
2. Put in the whole project: this pack's files, your code, the `results/` folder and `NOTES.md`. Keep `solve.py` and
   `run.py` in the top folder.
3. List your packages in `requirements.txt`. At the top of `NOTES.md`, write your Python version (3.10 or newer) and the
   commands that install and start everything.
4. **Never commit a key, password or `.env` file.** A public repository shows its whole history.
5. Test it as we will: clone the repository into a new folder, follow your own commands and run every part.
6. Leave the repository public and unchanged until we have reviewed it. We test the last commit made before the deadline.

It must run without a paid key: if you call an AI model, save its answers and make your code use the saved ones when
there is no key.

## Check your work

Check your results at any time with `python check.py`. It knows only a few answers. After you send your work we run your
code on **inputs you have not seen**, so do not write code for one particular file.

---

## Part 1: read the customer's order

`data/briefs.json` holds 10 orders in English and Hinglish. `data/rules.json` holds the workshop's rules. Turn each
order into a checked specification.

```bash
python solve.py briefs data/briefs.json results/briefs.json
```

Write a list with one object per order:

| Field | Value |
|---|---|
| `id` | the order's id |
| `status` | `ready`, or `needs_answer` when the workshop cannot start yet |
| `inner_diameter_mm` | number |
| `metal` | a name from `rules.json`, for example `gold_18k_yellow` |
| `stone_kind`, `stone_cut` | from the lists in `rules.json` |
| `stone_mm` | `[length, width]`; a round stone has the same number twice |
| `stone_count` | number |
| `setting` | `prong`, `bezel` or `none` |
| `band_thickness_mm` | number, as the customer asked, even when it breaks a rule |
| `questions_about` | what must be asked, any of `inner_diameter`, `metal`, `stone`, `band_thickness`; else `[]` |
| `sources` | for each value: from the customer, worked out, or a default (an object, in your own words) |

Use `null` for a value you do not know. A ring without a stone has `stone_kind` and `setting` `"none"`, `stone_count` 0,
and `null` for the cut and size. See `data/answers_sample.json` for three examples.

---

## Part 2: measure a 3D ring

`data/rings/` holds six 3D files. For each one, find the size of the finger hole and the weight in 18k yellow gold
(15.58 g/cm³).

```bash
python solve.py rings data/rings results/rings.json
```

| Field | Value |
|---|---|
| `id` | the file name |
| `is_ring` | `false` when there is no finger hole (12 to 26 mm wide) |
| `inner_diameter_mm` | the widest straight cylinder that passes through, like a workshop's ring gauge. Within 0.05 mm |
| `closed` | is the metal's surface closed, without gaps? |
| `weight_g_18k_yellow` | metal only, within 2%. `null` when it cannot be trusted |
| `reason` | needed when it is not a ring or not closed |

- The rings lie in any direction, and not at the origin.
- STL files are in millimetres. `ring_3.glb` has **no true scale**: all we know is that its round stone, the separate
  object `stone`, is 6.5 mm across. When a file has an object `stone`, that is always so.

---

## Part 3: measure stones in a photo

`data/photos/` holds five photos of loose stones lying flat beside a bank card (85.60 × 53.98 mm, with round corners).
Find every stone and measure it in millimetres.

```bash
python solve.py stones data/photos results/stones.json
```

| Field | Value |
|---|---|
| `id` | the file name |
| `status` | `ok`, or `refused` when the photo cannot be measured properly |
| `stones` | a list of `{"cut": "round" / "oval" / "emerald", "length_mm": ..., "width_mm": ...}`, each within 0.3 mm. `emerald` is the rectangle with cut corners |
| `reason` | needed when refused: what should the customer do differently? |

---

## Part 4: a build service that does not lose orders

`tools/fake_blender.py` stands in for Blender, which builds our rings. It is slow, only one can run at a time, and it
sometimes fails or hangs. Put a reliable web service in front of it.

```bash
python run.py --port 8900
```

| Request | Answer |
|---|---|
| `POST /jobs` with `{"size_us": 7}` and an optional `Idempotency-Key` header | `202` and `{"id", "status", ...}`. The same key and size again: the same job. The same key with another size: `409`. Bad input or a size outside 3 to 13: `422` |
| `GET /jobs/{id}` | `{"id", "status", "error"}`; status is `queued`, `running`, `done` or `failed`. Unknown id: `404` |
| `GET /jobs/{id}/file` | the finished STL file; `404` or `409` when there is none |

- A build that takes longer than `JOB_TIMEOUT_SECONDS` (environment variable, default 20) is stopped and marked `failed`.
- `error` says what went wrong in words a customer can read.
- Keep your data in the folder `DATA_DIR` (environment variable). We will cut the power in the middle of a build and
  start the service again: no job may be lost or stay `running` for ever.
- Do not change `fake_blender.py`.

---

## Part 5: `NOTES.md` (one to two pages)

1. What works, what does not, and how you checked.
2. The order you did the parts in, and why. Which part did you enjoy most, and which least?
3. One decision you made where the task was unclear.
4. Which AI tools you used, for what, and one time they were wrong.
5. A few sentences on each question:
   - How would you change `ring_1.stl` from US 7 to US 9 so that the stone, the prongs and the thickness of the band stay
     exactly the same?
   - The photos here are drawn by a computer. What would go wrong with real phone photos of real stones?
   - What would you change first in your build service if ARCEN had 1,000 orders a day and three machines?
