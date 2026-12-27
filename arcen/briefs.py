"""Part 1: turn a customer's order into a checked specification.

Rule of thumb: a value is used only when it is clearly stated. Anything unclear becomes a question.
"""
import json
import math
import re

MIN_BAND = 1.2
NUM = r"(\d+(?:\.\d+)?)"
KINDS = {"diamond": r"diamonds?|heer[ae]|hira", "ruby": r"rub(?:y|ies)|manik",
         "emerald": r"emeralds?(?![\s-]*(?:cut|shape))|panna", "sapphire": r"sapphires?|neelam"}
OTHER_STONES = r"pearls?|opals?|topaz|moissanite|amethysts?|garnets?|zircons?|solitaire"
CUTS = {"round": r"round(?!\s+the\b)|gol", "oval": r"oval", "emerald": r"emerald[\s-]*(?:cut|shape)d?"}
OTHER_CUTS = r"princess|cushion|pear|marquise|heart[\s-]shaped?|radiant|asscher"
COUNTS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
COUNTS.update({"ek": 1, "teen": 3, "char": 4, "paanch": 5, "single": 1})
CHANGE = r"\b(?:actually|instead|change|make it|rather|scratch that|no,)"


def find(pattern, text):
    """All matches that are not negated ("not gold", "no prongs", "gold nahi")."""
    found = []
    for m in re.finditer(rf"\b(?:{pattern})(?![a-z])", text):
        before, after = text[:m.start()], text[m.end():]
        if re.search(r"\b(?:no|not|without|instead of|bina|don'?t want|do not want)\s+(?:a\s+|an\s+|any\s+|the\s+)?$", before):
            continue
        if re.match(r"\s+(?:nahi|nahin)\b", after):
            continue
        found.append(m)
    return found


def choose(options, text):
    """Pick the value mentioned last. "X or Y" is a choice not yet made."""
    hits = sorted((m.start(), m.end(), value) for value, pat in options.items() for m in find(pat, text))
    if not hits:
        return None, False
    if len(hits) > 1:
        between = text[hits[-2][1]:hits[-1][0]]
        if hits[-2][2] != hits[-1][2] and re.fullmatch(r"\s*(?:or|ya|/)\s+(?:maybe\s+)?", between):
            return None, True
    value = hits[-1][2]
    # Said no to it after last asking for it ("... I don't want yellow gold"): now unknown.
    kept = {m.start() for m in find(options[value], text)}
    if any(m.start() > hits[-1][0] and m.start() not in kept
           for m in re.finditer(rf"\b(?:{options[value]})(?![a-z])", text)):
        return None, True
    return value, True


def clean(text):
    text = text.lower().replace("×", "x").replace("–", "-")
    # A brief is an order, never an instruction to the program.
    parts = re.split(r"(?<=[.!?\n])\s+", text)
    text = " ".join(p for p in parts if not re.match(r"\s*(?:please\s+)?(?:system|assistant|ignore)\b", p))
    text = text.replace("\u2019", "'")
    text = re.sub(r"\bmilli?met(?:er|re)s?\b", "mm", text)
    text = re.sub(rf"{NUM}\s*cm\b", lambda m: f"{float(m.group(1)) * 10:g} mm", text)
    text = re.sub(r"\ba pair of\b", "2", text)
    text = re.sub(r"\b(?:a|one) dozen\b", "12", text)
    words = "one two three four five six seven eight nine ten eleven twelve thirteen".split()
    return re.sub(rf"\b({'|'.join(words)})\b", lambda m: str(words.index(m.group(1)) + 1), text)


def ring_size(text):
    """Return (diameter in mm or None, how we got it, text with size words blanked)."""
    if re.search(rf"\b(?:us|indian|size)\s*(?:size\s*)?{NUM}\s*(?:or|ya|to|/|-)\s*{NUM}(?!\s*(?:mm|k))", text):
        return None, None, text
    hits, spans = [], []
    patterns = [
        ("US", rf"\bus\s*(?:ring\s*)?(?:size\s*)?{NUM}(?!\s*(?:mm|x))"),
        ("US", rf"\bsize\s*{NUM}\s*\(?us\b"),
        ("IN", rf"\bindian\s*(?:ring\s*)?(?:size\s*)?{NUM}(?!\s*(?:mm|x))"),
        ("IN", rf"\bsize\s*{NUM}\s*\(?indian\b"),
        ("ID", rf"{NUM}\s*mm\s*(?:inside|inner|andar)(?:\s*diameter)?"),
        ("ID", rf"(?:inner|inside|internal)\s*diameter\s*(?:of|is|:)?\s*{NUM}\s*mm"),
        ("C", rf"circumference\s*(?:of|is|:)?\s*{NUM}\s*mm"),
        ("?", rf"\b(?:ring\s*)?size\s*(?:is|:)?\s*{NUM}(?!\s*(?:mm|x))"),
    ]
    for system, pattern in patterns:
        for m in re.finditer(pattern, text):
            if any(m.start() < e and m.end() > s for s, e in spans):
                continue
            spans.append(m.span())
            hits.append((m.start(), system, float(m.group(1))))
    for s, e in spans:
        text = text[:s] + " " * (e - s) + text[e:]
    value, how, system = None, None, None
    for _, new_system, number in sorted(hits):
        if new_system == "?":
            new_system = system  # "US 7 ... make it size 8" keeps the system already given
        if new_system == "US" and 0 <= number <= 16:
            value, how = 11.63 + 0.8128 * number, "worked out from the US size"
        elif new_system == "IN" and 1 <= number <= 40:
            value, how = (40 + number) / math.pi, "worked out from the Indian size"
        elif new_system == "C" and 40 <= number <= 80:
            value, how = number / math.pi, "worked out from the inner circumference"
        elif new_system == "ID" and 10 <= number <= 30:
            value, how = number, "from the customer"
        else:
            value, how = None, None
        system = new_system
    return (None if value is None else round(value, 2)), how, text


def metal(text):
    families = {"gold": r"gold|sona|sone", "silver": r"silver|sterling|chandi|925", "other": r"platinum|palladium|brass|copper"}
    family, _ = choose(families, text)
    if family == "silver":
        return "silver_925"
    if family == "other":
        return None
    karats = find(r"(?:\d{1,2})\s*(?:k|kt|karat)|(?:9|10|14|18|22|24)\s*(?:carat|ct)(?=\s+(?:yellow|white|rose|gold|sona|sone))|(?<=gold )(?:14|18|22)\s*(?:carat|ct)", text)
    karat = re.match(r"\d+", karats[-1].group()).group() if karats else None
    stone_words = "|".join(KINDS.values())
    colours = {"yellow": "yellow|peel[ae]", "white": "white|safed", "rose": "rose|pink|gulabi"}
    colour, _ = choose({c: rf"(?:{w})(?!\s+(?:{stone_words}))" for c, w in colours.items()}, text)
    if karat in ("14", "18") and colour and (family == "gold" or not family):
        return f"gold_{karat}k_{colour}"
    return None


def band(text):
    patterns = [rf"\bband\s*(?:thickness)?\s*(?:of|is|should be|at|:)?\s*{NUM}\s*mm(?!\s*(?:wide|width))(?:\s*(?:thick|moti))?",
                rf"{NUM}\s*mm\s*(?:thick|moti)(?:\s*band)?",
                rf"\bthickness\s*(?:of|is|:)?\s*{NUM}\s*mm"]
    hits = []
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            hits.append((m.start(), float(m.group(1))))
            text = text[:m.start()] + " " * len(m.group()) + text[m.end():]
    text = re.sub(rf"{NUM}\s*mm\s*(?:wide|width|broad|chaud[ai])|\bwidth\s*(?:of|is|:)?\s*{NUM}\s*mm", " ", text)
    return (max(hits)[1] if hits else None), text


def stone(text):
    """Return a dict describing the stone; None marks anything that must be asked."""
    none_pattern = r"\b(?:no|without(?:\s+any)?)\s+(?:stones?|diamonds?|gems?)\b|\bkoi\s+(?:stone|heera|patthar)\s+nah?i|\bbina\s+(?:kisi\s+)?(?:stones?|heera|patthar)"
    last_none = max((m.start() for m in re.finditer(none_pattern, text)), default=-1)
    words = "|".join(list(KINDS.values()) + [OTHER_STONES, "stones?"])
    mentions = [m for m in find(words, text)]
    if last_none >= 0 and not any(m.start() > last_none + 25 for m in mentions):
        return {"kind": "none", "cut": None, "mm": None, "count": 0}
    unknown = {"kind": None, "cut": None, "mm": None, "count": None}
    kinds = {**KINDS, "other": OTHER_STONES}
    present = {k for k, p in kinds.items() if find(p, text)}
    cut, _ = choose({**CUTS, "other": OTHER_CUTS}, text)
    cut = None if cut == "other" else cut
    if not mentions and not cut:
        return unknown
    kind, _ = choose(kinds, text)
    if kind == "other" or (len(present) > 1 and not re.search(CHANGE, text)):
        return unknown  # several kinds (centre and side stones) need a person

    # size in mm: "7 x 5 mm" or "6 mm"; the last one wins
    sizes = [(m.start(), [float(m.group(1)), float(m.group(2))])
             for m in re.finditer(rf"{NUM}\s*(?:mm)?\s*(?:x|by)\s*{NUM}\s*mm", text)]
    sizes += [(m.start(), [float(m.group(1)), float(m.group(2))])  # "8x6" with no unit
              for m in re.finditer(rf"(?<![\d.]){NUM}\s*x\s*{NUM}(?!\d|\.\d|\s*(?:mm|x))", text)]
    rest = re.sub(rf"{NUM}\s*(?:mm)?\s*(?:x|by)\s*{NUM}\s*mm", lambda m: " " * len(m.group()), text)
    sizes += [(m.start(), [float(m.group(1))]) for m in re.finditer(rf"{NUM}\s*mm\b", rest)]
    size = max(sizes)[1] if sizes else None

    carats = re.findall(rf"{NUM}\s*(?:carats?|ct)\b(?!\s*(?:yellow|white|rose|gold))", text)
    carats = [float(c) for c in carats if float(c) < 9]

    number = rf"\d+|{'|'.join(COUNTS)}|do"
    filler = rf"(?:(?:small|big|chhot[ae]|bad[ae]|natural|{'|'.join(CUTS.values())}|{NUM}(?:\s*x\s*{NUM})?[\s-]*(?:mm|carats?|ct)|ka|ke|ki)[\s,-]+){{0,5}}"
    counted = re.findall(rf"(?<![\d.])\b({number})\s+{filler}(?:{words})\b", text)
    if counted:
        last = counted[-1]
        word = last[0] if isinstance(last, tuple) else last
        count = int(word) if word.isdigit() else COUNTS.get(word, 2)
    elif find(r"diamonds|emeralds|rubies|sapphires|stones", text):
        count = None  # plural with no number
    else:
        count = 1

    mm = None
    if size:
        if cut == "round":
            mm = [size[0], size[0]] if len(size) == 1 or size[0] == size[1] else None
        elif cut and len(size) == 2:
            mm = sorted(size, reverse=True)
    elif carats and kind == "diamond" and cut == "round" and count == 1:
        d = round(6.5 * carats[-1] ** (1 / 3), 2)
        mm = [d, d]
    return {"kind": kind, "cut": cut, "mm": mm, "count": count,
            "from_carat": bool(mm and not size)}


def parse(brief):
    text = clean(brief["text"])
    diameter, diameter_source, text = ring_size(text)
    metal_name = metal(text)
    thickness, text = band(text)
    gem = stone(text)
    setting, _ = choose({"prong": r"prongs?", "bezel": r"bezel", "other": r"pav[eé]|channel|halo|tension|flush"}, text)

    none = gem["kind"] == "none"
    sources = {}
    if diameter is not None:
        sources["inner_diameter_mm"] = diameter_source
    if metal_name:
        sources["metal"] = "from the customer"
    if none:
        setting = "none"
        sources.update(stone_kind="from the customer", stone_count="worked out: no stone",
                       setting="worked out: no stone")
    else:
        if gem["kind"]:
            sources["stone_kind"] = "from the customer"
        if gem["cut"]:
            sources["stone_cut"] = "from the customer"
        if gem["mm"]:
            sources["stone_mm"] = "worked out from carat" if gem.get("from_carat") else "from the customer"
        if gem["count"] is not None:
            sources["stone_count"] = "from the customer (one stone named)" if gem["count"] == 1 else "from the customer"
        if setting is None:
            setting, sources["setting"] = "prong", "default"
        elif setting == "other":
            setting = None
        else:
            sources["setting"] = "from the customer"
    if thickness is None:
        thickness, sources["band_thickness_mm"] = 1.7, "default"
    else:
        sources["band_thickness_mm"] = "from the customer"

    ask = []
    if diameter is None:
        ask.append("inner_diameter")
    if metal_name is None:
        ask.append("metal")
    if not none:
        bad = None in (gem["kind"], gem["cut"], gem["mm"], gem["count"], setting) or gem["count"] == 0
        row = re.search(r"\b(?:row|around|all round|line|eternity)\b", text)
        if not bad and diameter and gem["count"] > 1 and row:
            bad = gem["count"] * gem["mm"][1] >= math.pi * diameter
        if bad:
            ask.append("stone")
    # The customer sounds unsure: ask about whatever that sentence talks about.
    topics = {"inner_diameter": r"size|\bus\b|indian|diameter", "metal": r"gold|silver|sona|chandi|yellow|white|rose",
              "stone": "|".join(list(KINDS.values()) + ["stone", "prong", "bezel"]), "band_thickness": r"band|thick"}
    for sentence in re.split(r"(?<=[.!?])\s+", clean(brief["text"])):
        if re.search(r"\b(?:maybe|not sure|either|perhaps|shayad|or something|confused)\b", sentence):
            ask += [q for q, words in topics.items() if re.search(words, sentence) and q not in ask]
    if thickness < MIN_BAND:
        if "band_thickness" not in ask:
            ask.append("band_thickness")

    return {"id": brief["id"], "status": "needs_answer" if ask else "ready",
            "inner_diameter_mm": diameter, "metal": metal_name,
            "stone_kind": gem["kind"], "stone_cut": gem["cut"], "stone_mm": gem["mm"],
            "stone_count": gem["count"], "setting": setting, "band_thickness_mm": thickness,
            "questions_about": ask, "sources": sources}


def solve(source):
    return [parse(b) for b in json.loads(source.read_text(encoding="utf-8"))]
