"""Integrated spacing report + visual dashboard.

Run as part of run_all (after the font is built): writes
  build/spacing_report.json  — machine-readable metrics (CI / history)
  build/spacing_report.html  — the dashboard: scorecard, per-letter imbalance
                               table, control-string battery, kern words,
                               pangram, brand, and the squint + upside-down
                               validations — all 1:1 with the shipped font.

Everything renders from load_tuned(cfg) so the dashboard IS the font.
"""
import json
from pathlib import Path

from pipeline.vizkit import load_tuned, render_svg, squint_uri, flip_uri
from pipeline.spacing_metrics import (control_imbalance, summary, word_gaps,
                                      word_evenness)

ROOT = Path(__file__).resolve().parent.parent

# one string per line, grouped — the standard control-string battery for a
# caps-only face (controls H + O), plus kern-stress words, pangram and brand.
GROUPS = [
    ("Calibrate", ["HHHH OOOO HOHO"]),
    ("Each letter between H (straight control)",
     ["HAH HBH HCH HDH HEH HFH HGH HIH", "HJH HKH HLH HMH HNH HPH HQH HRH",
      "HSH HTH HUH HVH HWH HXH HYH HZH"]),
    ("Each letter between O (round control)",
     ["OAO OBO OCO ODO OEO OFO OGO OIO", "OJO OKO OLO OMO ONO OPO OQO ORO",
      "OSO OTO OUO OVO OWO OXO OYO OZO"]),
    ("Figures", ["H0H H1H H2H H3H H4H H5H H6H H7H H8H H9H"]),
    ("Kern-stress words", ["WAVE AVATAR YANKEE VODKA WALTZ AWKWARD PROXY",
                           "LAYER TRACK FLYAWAY VOLVO TATTVA"]),
    ("Pangram", ["LYNX TUFT FROGS DOLPHINS ABDUCT BY PROXY",
                 "THE EVER AWKWARD KLUTZ QUICK BROWN FOX"]),
    ("Brand", ["PLAYER", "SOUL PLAYER", "SOUL AUDIO"]),
]
VALIDATE = ["SOUL PLAYER", "THE QUICK BROWN FOX"]


def metrics(cfg):
    data = load_tuned(cfg)
    cap = data["cap_height"]
    umm = 20.0 / cap
    s = summary(data, cfg)
    ev, worst = word_evenness(data, cfg)
    s["reading_rms_mm"] = round(ev * umm, 2)
    s["worst_words"] = [(w, round(r * umm, 2)) for w, r in worst]
    imb = control_imbalance(data, cfg)
    letters = sorted(imb.items(), key=lambda kv: -abs(kv[1]["gap_imb"]))
    rows = [{
        "letter": L, "gap_imb_mm": round(v["gap_imb"] * umm, 2),
        "diagonal": v["diagonal"],
        "gap_l_mm": round(v["gap_l"] * umm, 2), "gap_r_mm": round(v["gap_r"] * umm, 2),
    } for L, v in letters]
    kern = {w: [(p, round(mg * umm, 2)) for p, mg, ar in word_gaps(data, cfg, w)]
            for w in ("PLAYER", "SOUL PLAYER", "AVATAR", "WAVE")}
    return {"summary": {k: (round(v, 1) if isinstance(v, float) else v)
                        for k, v in s.items()},
            "letters": rows, "kern": kern}


def _pill(ok):
    return ("#18a558" if ok else "#d23b3b")


def _scorecard(m):
    s = m["summary"]
    flagged = ", ".join(s["flagged"]) or "none"
    read = s.get("reading_rms_mm", 0)
    spacing_ok = s["n_flagged"] == 0
    read_ok = read < 1.5   # realistic for a diagonal-heavy marker hand
    worst = ", ".join(f"{w} {r}" for w, r in s.get("worst_words", [])[:4]) or "—"
    return (f'<div class="cards">'
            f'<div class="card" style="border-left:4px solid {_pill(read_ok)}"><b>{read:.2f}mm</b>'
            f'<span>READING evenness — pair-gap RMS in words (kern on) · &lt;1.5 = even</span></div>'
            f'<div class="card" style="border-left:4px solid {_pill(spacing_ok)}"><b>{s["gap_rms"]}u</b>'
            f'<span>SPACING — straight-letter H/O imbalance (kern off) · &lt;5 = centred</span></div>'
            f'<div class="card" style="border-left:4px solid {_pill(spacing_ok)}"><b>{s["n_flagged"]}</b>'
            f'<span>letters off-centre ({flagged})</span></div>'
            f'</div>'
            f'<p class="sub" style="margin:-10px 0 18px">hardest words (mm RMS): {worst} '
            f'— diagonal-heavy words (all-apex letters) are the floor of what kerning can even</p>')


def _table(m):
    head = ("<tr><th>letter</th><th>gap imbalance (mm)</th>"
            "<th>left · right</th><th>type</th></tr>")
    rows = []
    for r in m["letters"]:
        imb = r["gap_imb_mm"]
        if r["diagonal"]:
            # structural asymmetry — not a sidebearing defect; evened by kerning
            # (see the green READING score). Neutral, not alarming red.
            col = "#8a93a3"
            kind = "diagonal · by shape → kerning"
        else:
            col = "#18a558" if abs(imb) < 0.5 else ("#e0922b" if abs(imb) < 1.2 else "#d23b3b")
            kind = "straight/round"
        bar = min(100, abs(imb) / 4.5 * 100)
        side = "left" if imb > 0 else "right"
        rows.append(
            f'<tr><td class="L">{r["letter"]}</td>'
            f'<td><span class="barwrap"><span class="bar" style="width:{bar:.0f}%;background:{col}"></span></span>'
            f'<b style="color:{col}">{imb:+.1f}</b> <small>hugs {side}</small></td>'
            f'<td>{r["gap_l_mm"]:.1f} · {r["gap_r_mm"]:.1f}</td>'
            f'<td><small>{kind}</small></td></tr>')
    return f'<table>{head}{"".join(rows)}</table>'


STALE_THRESHOLD = 15.0  # tuned straight-letter gap_rms is ~0.7u; >15 ⇒ stale file


def _stale_banner(m):
    if m["summary"]["gap_rms"] <= STALE_THRESHOLD:
        return ""
    return ('<div style="background:#fff3cd;border:1px solid #e0a93b;border-radius:10px;'
            'padding:12px 16px;margin:0 0 16px;color:#7a5a00;font-size:13px">'
            '⚠ <b>build/glyphs.json looks stale</b> — the straight-letter imbalance is far '
            'above the tuned ~0.7u, so this report may not reflect the shipped font. '
            'Run <code>python run_all.py</code> and regenerate.</div>')


def build_html(cfg, cap_mm=13.0):
    data = load_tuned(cfg)
    m = metrics(cfg)
    secs = []
    for title, lines in GROUPS:
        inner = "".join(
            f'<div class="svgwrap">{render_svg(t, data, cfg, cap_mm=cap_mm, title=t)}</div>'
            for t in lines)
        secs.append(f'<section><h2>{title}</h2>{inner}</section>')
    vals = []
    for w in VALIDATE:
        vals.append(
            f'<div class="vrow"><div class="svgwrap">{render_svg(w, data, cfg, cap_mm=cap_mm, title=w)}</div>'
            f'<figure><img src="{squint_uri(w, data, cfg)}"><figcaption>squint — even grey = even spacing</figcaption></figure>'
            f'<figure><img src="{flip_uri(w, data, cfg)}"><figcaption>upside-down — gaps as shape</figcaption></figure></div>')
    html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Soulaudio Grit — spacing report</title><style>
body{{margin:0;background:#ecebe6;color:#1c1b19;font-family:ui-monospace,SFMono-Regular,monospace}}
.page{{max-width:1500px;margin:0 auto;padding:28px 30px 80px}}
h1{{font-size:20px;margin:0 0 4px}} .sub{{color:#888;font-size:12px;margin:0 0 20px}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin:0 0 24px}}
.card{{background:#fff;border:1px solid #ddd;border-radius:10px;padding:14px 18px;min-width:130px}}
.card b{{display:block;font-size:22px}} .card span{{font-size:10px;color:#888}}
h2{{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#777;margin:24px 0 8px}}
section,.valbox{{background:#fff;border:1px solid #ddd;border-radius:10px;padding:12px 14px;margin:0 0 16px}}
.svgwrap{{overflow-x:auto;margin:6px 0}} .svgwrap svg{{display:block;height:auto;max-width:none}}
table{{border-collapse:collapse;width:100%;background:#fff;border:1px solid #ddd;border-radius:10px;overflow:hidden;font-size:12px}}
th,td{{text-align:left;padding:5px 10px;border-bottom:1px solid #eee}} th{{color:#888;font-weight:600}}
td.L{{font-weight:700;font-size:14px;width:38px}} small{{color:#999}}
.barwrap{{display:inline-block;width:90px;height:6px;background:#f0efe9;border-radius:3px;vertical-align:middle;margin-right:8px;overflow:hidden}}
.bar{{display:block;height:100%}}
.vrow{{display:flex;gap:20px;align-items:center;flex-wrap:wrap}} figure{{margin:0}}
figure img{{display:block;max-height:88px}} figcaption{{font-size:10px;color:#999;margin-top:3px;max-width:300px}}
</style></head><body><div class="page">
<h1>Soulaudio Grit — spacing report</h1>
<p class="sub">1:1 with the shipped font · mm ruler · control-string method (Tracy) · squint + upside-down validation</p>
{_stale_banner(m)}
{_scorecard(m)}
<h2>Per-letter imbalance (H/O control test)</h2>
{_table(m)}
<h2>Visual validation</h2><div class="valbox">{''.join(vals)}</div>
{''.join(secs)}
</div></body></html>"""
    return html, m


def report(cfg, out_dir="build"):
    out = Path(out_dir)
    html, m = build_html(cfg)
    (out / "spacing_report.html").write_text(html, encoding="utf-8")
    (out / "spacing_report.json").write_text(json.dumps(m, indent=2))
    s = m["summary"]
    if s["gap_rms"] > STALE_THRESHOLD:
        print(f"  WARNING: gap_rms={s['gap_rms']}u >> expected ~0.7u — build/glyphs.json "
              f"is likely STALE; run `python run_all.py` before trusting this.")
    print(f"spacing report: gap_rms={s['gap_rms']}u  reading={s.get('reading_rms_mm')}mm  "
          f"flagged={s['flagged'] or 'none'} -> build/spacing_report.html")
    return m


def main():
    from pipeline.config import load_config
    report(load_config())


if __name__ == "__main__":
    main()
