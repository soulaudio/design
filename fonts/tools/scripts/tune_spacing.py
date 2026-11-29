"""Iterative spacing tuner — the convergence loop behind "N iterations".

Centres each straight/round letter in the H/O control test by shifting its ink
inside its advance box (advance unchanged), damped, for N rounds. Diagonals are
left alone (they are kerning territory). Writes the converged per-glyph shifts to
glyph_map.json as `sidebearing_adjust`, which run_all applies on the next build.

    python scripts/tune_spacing.py [iters] [rate]
"""
import sys
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.vizkit import load_glyphs                          # noqa: E402
from pipeline.config import load_config                          # noqa: E402
from pipeline.spacing_metrics import (control_imbalance, summary,  # noqa: E402
                                      apply_shift)

CLAMP = 120.0   # max |shift| in font units


def tune(data, cfg, iters=20, rate=0.6, log=print):
    shifts = dict(cfg.sidebearing_adjust or {})
    history = []
    for it in range(iters + 1):
        d2 = apply_shift(data, shifts)
        imb = control_imbalance(d2, cfg)
        s = summary(d2, cfg)
        history.append(s["gap_rms"])
        log(f"  iter {it:2d}: gap_rms={s['gap_rms']:6.1f}u  "
            f"area_rms={s['area_rms']/1000:6.1f}k  flagged={s['flagged']}")
        if it == iters:
            break
        for L, v in imb.items():
            if v["diagonal"]:
                continue
            # gap_imb = gap_l - gap_r. Shift ink by -gap_imb/2 drives it to 0.
            step = -rate * v["gap_imb"] / 2.0
            nv = max(-CLAMP, min(CLAMP, shifts.get(L, 0.0) + step))
            shifts[L] = nv
    # round + drop near-zero
    shifts = {k: round(v, 1) for k, v in shifts.items() if abs(v) >= 1.0}
    return shifts, history


def main():
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    rate = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
    data = load_glyphs()
    cfg = load_config()
    print(f"tuning {iters} iterations (rate {rate}) ...")
    shifts, hist = tune(data, cfg, iters, rate)
    print(f"\ngap_rms {hist[0]:.1f} -> {hist[-1]:.1f} u  "
          f"({(1-hist[-1]/hist[0])*100:.0f}% more even)")
    print("converged shifts (units):",
          {k: shifts[k] for k in sorted(shifts)})
    # merge into glyph_map.json
    gm_path = ROOT / "glyph_map.json"
    gm = json.loads(gm_path.read_text()) if gm_path.exists() else {}
    gm["sidebearing_adjust"] = shifts
    gm_path.write_text(json.dumps(gm, indent=2))
    print("wrote sidebearing_adjust ->", gm_path.name,
          "(run `python run_all.py` to bake it in)")


if __name__ == "__main__":
    main()
