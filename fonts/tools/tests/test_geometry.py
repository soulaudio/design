import numpy as np
from pipeline.geometry import trace_bitmap, contour_bbox


def test_trace_solid_square_one_contour():
    img = np.full((100, 100), 255, np.uint8)
    img[10:90, 10:90] = 0  # ink square
    cs = trace_bitmap(img)
    assert len(cs) == 1
    x0, y0, x1, y1 = contour_bbox(cs)
    assert 5 <= x0 <= 15 and 85 <= x1 <= 95


def test_trace_ring_has_counter():
    img = np.full((100, 100), 255, np.uint8)
    img[10:90, 10:90] = 0
    img[30:70, 30:70] = 255
    cs = trace_bitmap(img)
    assert len(cs) == 2  # outer + counter


def test_contour_starts_with_move_ends_close():
    img = np.full((50, 50), 255, np.uint8)
    img[10:40, 10:40] = 0
    c = trace_bitmap(img)[0]
    assert c.points[0][0] == "move" and c.points[-1][0] == "close"
