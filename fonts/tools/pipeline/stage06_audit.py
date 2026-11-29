from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from pipeline.config import Config


def _bbox(points_lists):
    xs = []
    ys = []
    for pts in points_lists:
        for p in pts:
            if p[0] in ("move", "line"):
                xs.append(p[1])
                ys.append(p[2])
            elif p[0] == "curve":
                xs += [p[1], p[3], p[5]]
                ys += [p[2], p[4], p[6]]
    if not xs:
        return (0, 0, 0, 0)
    return (min(xs), min(ys), max(xs), max(ys))


def compute_metrics_rows(data):
    rows = []
    for name, g in sorted(data["glyphs"].items()):
        x0, y0, x1, y1 = _bbox(g["contours"])
        adv = g["advance"]
        rows.append({"glyph": name, "advance": adv, "lsb": round(x0),
                     "rsb": round(adv - x1), "bottom": round(y0), "top": round(y1),
                     "width": round(x1 - x0)})
    return rows


def _flags(rows, cfg):
    # tolerance = the largest legitimate overshoot (point overshoot) + a small margin
    tol = getattr(cfg, "point_overshoot", cfg.overshoot) + 6
    out = []
    skip = {"space", "hyphen", "period", "comma", "colon"}   # intentional non-cap heights
    for r in rows:
        if r["glyph"] in skip:
            continue
        if abs(r["bottom"]) > tol and r["top"] > 10:
            out.append(f'{r["glyph"]}: baseline off by {r["bottom"]}')
        if r["top"] and abs(r["top"] - cfg.cap_height) > tol + 8:
            out.append(f'{r["glyph"]}: cap height {r["top"]} (target {cfg.cap_height})')
    return out


def audit(data, ttf_path, out_dir, cfg=None):
    cfg = cfg or Config()
    out_dir = Path(out_dir)
    rows = compute_metrics_rows(data)
    lines = ["# Soulaudio Grit — audit", "",
             f"units/em {data['units_per_em']}, cap {data['cap_height']}, "
             f"italic {data['italic_angle']:.1f}°", "",
             "| glyph | adv | lsb | rsb | width | bottom | top |",
             "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['glyph']} | {r['advance']} | {r['lsb']} | {r['rsb']} | "
                     f"{r['width']} | {r['bottom']} | {r['top']} |")
    flags = _flags(rows, cfg)
    lines += ["", "## Flags", ""] + ([f"- {f}" for f in flags] if flags else ["- none"])
    (out_dir / "audit.md").write_text("\n".join(lines), encoding="utf-8")
    _render_specimen(ttf_path, out_dir / "specimen.png", cfg)
    _render_guides(ttf_path, out_dir / "guides.png", cfg)
    return rows


def _render_specimen(ttf, path, cfg):
    font = ImageFont.truetype(str(ttf), 120)
    lines = ["ABCDEFGHIJKLM", "NOPQRSTUVWXYZ", "0123456789",
             "THE QUICK BROWN FOX", "HOHOHOHO  HAHOHAH", "SOULAUDIO GRIT"]
    W = 1700
    H = 150 * len(lines) + 70
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    y = 35
    for ln in lines:
        d.text((40, y), ln, font=font, fill="black")
        y += 150
    img.save(path)


def _render_guides(ttf, path, cfg):
    size = 200
    font = ImageFont.truetype(str(ttf), size)
    img = Image.new("RGB", (1500, 340), "white")
    d = ImageDraw.Draw(img)
    baseline = 260
    cap_px = int(size * cfg.cap_height / 1000)
    over_px = int(size * cfg.overshoot / 1000)
    d.line([(0, baseline), (1500, baseline)], fill=(220, 40, 40))           # baseline
    d.line([(0, baseline - cap_px), (1500, baseline - cap_px)], fill=(40, 90, 220))  # cap line
    d.line([(0, baseline + over_px), (1500, baseline + over_px)], fill=(220, 180, 180))
    d.line([(0, baseline - cap_px - over_px), (1500, baseline - cap_px - over_px)],
           fill=(180, 200, 240))
    d.text((20, baseline), "HOQADEJSG08", font=font, fill="black", anchor="ls")
    img.save(path)


def main():
    data = json.load(open("build/glyphs.json"))
    audit(data, "build/SoulaudioGrit.ttf", "build")
    print("audit written to build/audit.md, specimen.png, guides.png")


if __name__ == "__main__":
    main()
