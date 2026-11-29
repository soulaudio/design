from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw


def otsu_threshold(gray: np.ndarray) -> int:
    hist = np.bincount(gray.ravel(), minlength=256).astype(float)
    tot = gray.size
    sum_all = (np.arange(256) * hist).sum()
    wB = sumB = 0.0
    best = -1.0
    thr = 127
    for t in range(256):
        wB += hist[t]
        if wB == 0:
            continue
        wF = tot - wB
        if wF == 0:
            break
        sumB += t * hist[t]
        mB = sumB / wB
        mF = (sum_all - sumB) / wF
        v = wB * wF * (mB - mF) ** 2
        if v > best:
            best = v
            thr = t
    return thr


def to_ink_image(gray: np.ndarray, thr: int) -> np.ndarray:
    """ink(<=thr) -> 0, else 255 (potrace convention)."""
    return np.where(gray <= thr, 0, 255).astype(np.uint8)


def label_components(ink_mask: np.ndarray) -> list:
    """ink_mask: bool, True=ink. Returns boxes (x0,y0,x1,y1,mask)."""
    try:
        from scipy import ndimage
        lbl, n = ndimage.label(ink_mask)
        boxes = []
        for i in range(1, n + 1):
            ys, xs = np.where(lbl == i)
            boxes.append((int(xs.min()), int(ys.min()), int(xs.max()) + 1,
                          int(ys.max()) + 1, (lbl == i)))
        return boxes
    except ImportError:
        return _bfs_components(ink_mask)


def _bfs_components(mask: np.ndarray) -> list:
    from collections import deque
    H, W = mask.shape
    seen = np.zeros_like(mask, bool)
    boxes = []
    for y in range(H):
        for x in range(W):
            if mask[y, x] and not seen[y, x]:
                q = deque([(y, x)])
                seen[y, x] = True
                xs0 = xs1 = x
                ys0 = ys1 = y
                comp = []
                while q:
                    cy, cx = q.popleft()
                    comp.append((cy, cx))
                    xs0 = min(xs0, cx); xs1 = max(xs1, cx)
                    ys0 = min(ys0, cy); ys1 = max(ys1, cy)
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < H and 0 <= nx < W and mask[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                q.append((ny, nx))
                m = np.zeros_like(mask)
                for (cy, cx) in comp:
                    m[cy, cx] = True
                boxes.append((xs0, ys0, xs1 + 1, ys1 + 1, m))
    return boxes


def filter_noise(boxes: list, height_frac: float = 0.55) -> list:
    """Isolate letter blobs from specks and border lines.

    Letters all share roughly the cap height, so height (not area) is the robust
    signal — area would wrongly drop thin glyphs like I or 1. We first drop
    line/border components by aspect ratio, then keep blobs whose height is at
    least `height_frac` of the tallest remaining (letter) blob.
    """
    if not boxes:
        return boxes
    # 1) drop line-like / border components
    non_line = []
    for b in boxes:
        w, h = b[2] - b[0], b[3] - b[1]
        if max(w, h) / max(1, min(w, h)) > 8:
            continue
        non_line.append(b)
    if not non_line:
        return non_line
    # 2) keep blobs close to the tallest remaining height (the letters)
    max_h = max(b[3] - b[1] for b in non_line)
    return [b for b in non_line if (b[3] - b[1]) >= height_frac * max_h]


def group_rows(boxes: list, nrows: int) -> list:
    """Cluster boxes into nrows by vertical center; each row sorted by x."""
    boxes = sorted(boxes, key=lambda b: (b[1] + b[3]) / 2)
    centers = [(b[1] + b[3]) / 2 for b in boxes]
    if nrows == 1:
        return [sorted(boxes, key=lambda b: b[0])]
    gaps = [(centers[i + 1] - centers[i], i) for i in range(len(centers) - 1)]
    gaps.sort(reverse=True)
    cut = sorted(i for _, i in gaps[:nrows - 1])
    rows = []
    start = 0
    for c in cut:
        rows.append(sorted(boxes[start:c + 1], key=lambda b: b[0]))
        start = c + 1
    rows.append(sorted(boxes[start:], key=lambda b: b[0]))
    return rows


def assign_row(boxes: list, sequence: str) -> dict:
    seq = sequence.replace(" ", "")
    ordered = sorted(boxes, key=lambda b: b[0])
    if len(ordered) != len(seq):
        raise ValueError(f"expected {len(seq)} glyphs ({seq}) but found {len(ordered)}")
    return {ch: ordered[i] for i, ch in enumerate(seq)}


PAGE_ROWS = {0: ["ABODEKM"], 1: ["EKMNP", "RSUVX"],
             2: ["YZIFCQWG", "HLT"], 3: ["123456789"]}
# duplicates: pick page0 instance for E K M (cleanest baseline sample)
PREFER = {"E": 0, "K": 0, "M": 0}


def segment_all(pages_dir: Path, out_dir: Path) -> dict:
    pages_dir = Path(pages_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chosen = {}
    contact_cells = []
    for pno, rows in PAGE_ROWS.items():
        gray = np.array(Image.open(pages_dir / f"page{pno}.png").convert("L"))
        thr = otsu_threshold(gray)
        ink = to_ink_image(gray, thr)
        boxes = filter_noise(label_components(ink < 128))
        grouped = group_rows(boxes, len(rows))
        for row_boxes, seq in zip(grouped, rows):
            mapping = assign_row(row_boxes, seq)
            for ch, b in mapping.items():
                if ch in chosen and PREFER.get(ch, 99) != pno:
                    continue
                x0, y0, x1, y1, mask = b
                pad = 6
                ys = slice(max(0, y0 - pad), y1 + pad)
                xs = slice(max(0, x0 - pad), x1 + pad)
                # keep only this component's ink; blank neighbour slivers / specks
                crop = np.where(mask[ys, xs], ink[ys, xs], 255).astype(np.uint8)
                p = out_dir / f"{ch}.png"
                Image.fromarray(crop).save(p)
                chosen[ch] = p
                contact_cells.append((ch, crop))
    _write_contact_sheet(contact_cells, out_dir.parent / "contact_sheet.png")
    return chosen


def _write_contact_sheet(cells, path):
    if not cells:
        return
    cell = 140
    cols = 8
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("L", (cols * cell, rows * cell), 255)
    d = ImageDraw.Draw(sheet)
    for i, (ch, crop) in enumerate(cells):
        im = Image.fromarray(crop)
        im.thumbnail((cell - 20, cell - 28))
        cx, cy = (i % cols) * cell, (i // cols) * cell
        sheet.paste(im, (cx + 10, cy + 6))
        d.text((cx + 6, cy + cell - 18), ch, fill=0)
    sheet.save(path)


def main():
    segment_all(Path("sources/pages"), Path("sources/glyphs"))


if __name__ == "__main__":
    main()
