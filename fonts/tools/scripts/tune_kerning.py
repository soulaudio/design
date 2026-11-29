"""Kerning tuner — evens how WORDS read by compressing the spread of adjacent
nearest-gaps toward the corpus median. Diagonal pairs (big splits / collisions)
are exactly what this pulls in; mid-range pairs are left alone.

Pure "force every gap to the median" distorts (a diagonal's nearest point is one
corner), so we compress only part-way (`--compress`), clamp hard, and the squint
test is the arbiter. Writes the merged table to glyph_map.json -> Config.kerning.

    python scripts/tune_kerning.py [iters] [--compress 0.4] [--rate 0.7]
"""
import sys
import json
import copy
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.vizkit import load_tuned, layout, pair_fit           # noqa: E402
from pipeline.config import load_config, Config                   # noqa: E402
from pipeline.spacing_metrics import CORPUS, word_evenness        # noqa: E402

KCLAMP = 130.0    # max |kern| in font units — keeps corrections modest & safe
DEADZONE = 0.9    # mm; pairs this close to the median are left alone
MIN_GAP = 3.8     # mm; never kern a pair tighter than this (no collisions)
MAX_GAP = 7.8     # mm; nor looser than this


def _pair_gaps(data, cfg):
    cap = data["cap_height"]
    over = max(cfg.point_overshoot, cfg.round_overshoot)
    gaps = {}
    for w in CORPUS:
        for seg in w.split():
            for f in pair_fit(layout(seg, data, cfg), cap, over):
                gaps.setdefault(f["pair"], f["mingap"])
    return gaps


def tune(data, cfg, compress=0.45, log=print):
    """One-pass analytic tuner. Nearest-gap is ~linear in kern (shifting b by K
    changes the gap by K), so measure each pair ONCE at kern=0 and solve:
    kern = clamp(desired - gap0), desired = median pulled `compress` of the way +
    hard [MIN_GAP, MAX_GAP] clamp so nothing collides or splits."""
    umm = 20.0 / data["cap_height"]
    dz, mn, mx = DEADZONE / umm, MIN_GAP / umm, MAX_GAP / umm
    c0 = copy.copy(cfg); c0.kerning = {}            # kern-free -> intrinsic gaps
    gap0 = _pair_gaps(data, c0)
    med = sorted(gap0.values())[len(gap0) // 2]
    log(f"  intrinsic gap range {min(gap0.values())*umm:.1f}-{max(gap0.values())*umm:.1f}mm, "
        f"median {med*umm:.1f}mm")
    kern = {k: float(v) for k, v in Config().kerning.items()}   # fresh from base
    for pair, g0 in gap0.items():
        if abs(g0 - med) < dz:
            kern.pop(pair, None); continue
        desired = min(mx, max(mn, med + compress * (g0 - med)))
        k = max(-KCLAMP, min(KCLAMP, desired - g0))
        if abs(k) >= 1:
            kern[pair] = k
        else:
            kern.pop(pair, None)
    return {k: int(round(v)) for k, v in kern.items() if abs(v) >= 1}


def main():
    args = [a for a in sys.argv[1:]]
    compress = float(args[args.index("--compress") + 1]) if "--compress" in args else 0.45
    data = load_tuned(load_config())
    cfg = load_config()
    print(f"tuning kerning (one-pass analytic, compress={compress})")
    kern = tune(data, cfg, compress)
    gm_path = ROOT / "glyph_map.json"
    gm = json.loads(gm_path.read_text()) if gm_path.exists() else {}
    gm["kerning"] = kern
    gm_path.write_text(json.dumps(gm, indent=2))
    print(f"wrote {len(kern)} kern pairs -> glyph_map.json "
          f"(run `python run_all.py` to bake in)")


if __name__ == "__main__":
    main()
