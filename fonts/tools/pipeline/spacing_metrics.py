"""Objective spacing metrics, built on the control-string method (Walter Tracy /
HT Letterspacer). Everything measures the EXACT outlines (via vizkit), so the
numbers match what the eye sees in the squint test.

Caps-only face -> controls are H (straight) and O (round). A well-spaced letter
sits centred in `H_H` and `O_O`: equal nearest-gap AND equal white area on both
sides. Diagonals (A V W Y ...) are inherently lopsided by nearest-gap — that is
kerning territory, flagged separately.
"""
import copy
import string
from pipeline.vizkit import layout, pair_fit, shift_contours_x, apply_shift  # noqa: F401


def _kernfree(cfg):
    """A cfg clone with kerning removed — the control-string method validates
    SPACING (sidebearings), which is done before kerning. Kerning is a per-pair
    layer measured separately by word_evenness."""
    c = copy.copy(cfg)
    c.kerning = {}
    return c


# letters whose nearest-gap asymmetry is structural (open side) — judged by AREA,
# not by nearest-gap, and corrected with kerning rather than sidebearings.
DIAGONAL = set("AVWXYTLKZ")


def _gaps(text, data, cfg):
    """{pair: (mingap_units, area_units2)} for adjacent glyphs of `text`."""
    cap = data["cap_height"]
    over = max(cfg.point_overshoot, cfg.round_overshoot)
    placed = layout(text, data, cfg)
    return {f["pair"]: (f["mingap"], f["area"]) for f in pair_fit(placed, cap, over)}


def control_imbalance(data, cfg, letters=None):
    """Per-letter L/R imbalance between H and O controls.

    Returns {L: {gap_l, gap_r, area_l, area_r, gap_imb, area_imb}} in font units,
    where *_l is the left side (control->L) and *_r the right (L->control), and
    imb = left - right (positive => letter hugs its right neighbour / sits left).
    """
    letters = letters or [c for c in string.ascii_uppercase if c in data["glyphs"]]
    cfg = _kernfree(cfg)   # control-string method validates SPACING, kern-free
    out = {}
    for L in letters:
        if L in ("H", "O"):
            continue
        gH = _gaps(f"H{L}H", data, cfg)
        gO = _gaps(f"O{L}O", data, cfg)
        gl = (gH.get("H" + L, (0, 0))[0] + gO.get("O" + L, (0, 0))[0]) / 2
        gr = (gH.get(L + "H", (0, 0))[0] + gO.get(L + "O", (0, 0))[0]) / 2
        al = (gH.get("H" + L, (0, 0))[1] + gO.get("O" + L, (0, 0))[1]) / 2
        ar = (gH.get(L + "H", (0, 0))[1] + gO.get(L + "O", (0, 0))[1]) / 2
        out[L] = {"gap_l": gl, "gap_r": gr, "area_l": al, "area_r": ar,
                  "gap_imb": gl - gr, "area_imb": al - ar,
                  "diagonal": L in DIAGONAL}
    return out


def word_gaps(data, cfg, word):
    """[(pair, mingap_units, area_units2)] for a word (spaces split it)."""
    out = []
    for seg in word.split(" "):
        for pair, (mg, ar) in _gaps(seg, data, cfg).items():
            out.append((pair, mg, ar))
    return out


# representative corpus covering most adjacent pairs (brand + pangrams + kern words)
CORPUS = [
    "PLAYER", "SOUL PLAYER", "SOUL AUDIO",
    "THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG",
    "PACK MY BOX WITH FIVE DOZEN LIQUOR JUGS",
    "WAVE AVATAR YANKEE VODKA WALTZ AWKWARD PROXY",
    "LAYER TRACK FLYAWAY VOLVO HAMBURGER NO 1 HI-FI",
]


def word_evenness(data, cfg, corpus=None):
    """RMS deviation of adjacent-pair nearest-gaps from each word's own mean gap
    (font units). This is the 'does it READ even' score — low = even rhythm, the
    real target. Returns (rms, worst_words)."""
    corpus = corpus or CORPUS
    devs = []
    per_word = []
    for w in corpus:
        for seg in w.split():
            gs = [mg for _, mg, _ in word_gaps(data, cfg, seg)]
            if len(gs) >= 2:
                m = sum(gs) / len(gs)
                d = [g - m for g in gs]
                devs += d
                per_word.append((seg, _rms(d)))
    per_word.sort(key=lambda x: -x[1])
    return _rms(devs), per_word[:6]


def summary(data, cfg):
    """Overall evenness scores (lower = more even). Straight/round letters only
    for the gap score (diagonals excluded); area score over all letters."""
    imb = control_imbalance(data, cfg)
    straight = [v for L, v in imb.items() if not v["diagonal"]]
    gap_rms = _rms([v["gap_imb"] for v in straight]) if straight else 0.0
    area_rms = _rms([v["area_imb"] for v in imb.values()]) if imb else 0.0
    worst = sorted(imb.items(), key=lambda kv: -abs(kv[1]["gap_imb"]))
    flagged = [L for L, v in worst if not v["diagonal"] and abs(v["gap_imb"]) > 40]
    return {"gap_rms": gap_rms, "area_rms": area_rms,
            "flagged": flagged, "n_flagged": len(flagged)}


def _rms(xs):
    return (sum(x * x for x in xs) / len(xs)) ** 0.5 if xs else 0.0
