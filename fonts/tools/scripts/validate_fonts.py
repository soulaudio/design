"""Validate every built font format for correctness + installability.

Checks the things that make Windows/macOS reject a font ("not a valid font
file") and that a browser needs: required tables, the full name-table record set,
OS/2 REGULAR bit, cmap coverage, real outlines, and web-flavor wrappers.

    python scripts/validate_fonts.py [dir]
"""
import sys
import pathlib
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQ_TABLES = ["cmap", "head", "hhea", "hmtx", "maxp", "name", "OS/2", "post"]
REQ_NAME_IDS = {1: "family", 2: "subfamily", 3: "uniqueID", 4: "full", 5: "version", 6: "postscript"}
# every glyph the face ships: A–Z, 0–9, space, and the four punctuation marks
EXPECT_CHARS = [chr(c) for c in range(ord("A"), ord("Z") + 1)] + \
               [chr(c) for c in range(ord("0"), ord("9") + 1)] + [" ", ".", ",", "-", ":"]
SAMPLE = "SOULPAYER0.,-:"


def check(path):
    errs, warns, info = [], [], {}
    f = TTFont(str(path))
    ext = path.suffix.lower().lstrip(".")
    info["flavor"] = f.flavor or "(bare sfnt)"
    # web wrappers must declare the right flavor
    if ext in ("woff", "woff2") and f.flavor != ext:
        errs.append(f"flavor is {f.flavor!r}, expected {ext!r}")
    # outline kind + required tables
    outline = "glyf" if "glyf" in f else ("CFF " if "CFF " in f else None)
    if not outline:
        errs.append("no glyf or CFF outline table")
    for t in REQ_TABLES:
        if t not in f:
            errs.append(f"missing required table: {t}")
    # name table — the records whose absence = "not a valid font file"
    names = {r.nameID for r in f["name"].names} if "name" in f else set()
    for nid, label in REQ_NAME_IDS.items():
        if nid not in names:
            errs.append(f"name table missing ID {nid} ({label})")
    # OS/2 must mark a style; REGULAR bit (0x40) or a weight/italic bit
    if "OS/2" in f:
        fs = f["OS/2"].fsSelection
        if not (fs & 0x40) and not (fs & 0x01) and not (fs & 0x20):
            errs.append(f"OS/2 fsSelection={fs:#x} marks no style (need REGULAR/ITALIC/BOLD)")
        info["fsSelection"] = hex(fs)
    # cmap coverage
    cmap = f.getBestCmap()
    missing = [c for c in EXPECT_CHARS if ord(c) not in cmap]
    if missing:
        errs.append(f"cmap missing: {''.join(missing)!r}")
    info["glyphs"] = f["maxp"].numGlyphs
    info["cmap_entries"] = len(cmap)
    # real outlines (not empty) for a sample of glyphs
    gs = f.getGlyphSet()
    empties = []
    for ch in SAMPLE:
        gn = cmap.get(ord(ch))
        if not gn:
            continue
        from fontTools.pens.boundsPen import BoundsPen
        bp = BoundsPen(gs)
        gs[gn].draw(bp)
        if bp.bounds is None and ch != " ":
            empties.append(ch)
    if empties:
        errs.append(f"empty outlines for: {''.join(empties)!r}")
    # round-trip save (catches structural corruption)
    import io
    try:
        f.save(io.BytesIO())
    except Exception as e:  # noqa: BLE001
        errs.append(f"re-save failed: {e}")
    return errs, warns, info


def main():
    d = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build"
    files = sorted(p for p in d.glob("SoulaudioGrit.*")
                   if p.suffix.lower().lstrip(".") in ("otf", "ttf", "woff", "woff2"))
    if not files:
        files = sorted(p for p in d.glob("*.*")
                       if p.suffix.lower().lstrip(".") in ("otf", "ttf", "woff", "woff2"))
    print(f"Validating {len(files)} font file(s) in {d}\n")
    allok = True
    for p in files:
        errs, warns, info = check(p)
        ok = not errs
        allok &= ok
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {p.name}  ({p.stat().st_size:,} B)  "
              f"flavor={info.get('flavor')} glyphs={info.get('glyphs')} "
              f"cmap={info.get('cmap_entries')} OS/2.fsSel={info.get('fsSelection')}")
        for e in errs:
            print(f"        ERROR: {e}")
        for w in warns:
            print(f"        warn:  {w}")
    print("\n" + ("ALL FONTS VALID — installable + web-ready."
                  if allok else "VALIDATION FAILED — see errors above."))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()
