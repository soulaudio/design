import numpy as np
from pipeline.stage02_segment import otsu_threshold, to_ink_image, label_components, assign_row


def test_otsu_on_bimodal():
    # realistic bimodal: dark ink ~30, light paper ~200; threshold must separate them
    a = np.array([[30, 30, 200, 200]] * 4, np.uint8)
    thr = otsu_threshold(a)
    assert 30 <= thr < 200


def test_label_two_blobs():
    img = np.full((20, 40), 255, np.uint8)  # white
    img[5:15, 2:10] = 0                       # blob A (ink)
    img[5:15, 25:35] = 0                      # blob B (ink)
    boxes = label_components(to_ink_image(img, 127) < 128)  # ink mask (True=ink)
    assert len(boxes) == 2


def test_assign_row_orders_left_to_right():
    b_left = (2, 5, 10, 15, None)
    b_right = (25, 5, 35, 15, None)
    out = assign_row([b_right, b_left], "AB")
    assert set(out) == {"A", "B"}
    assert out["A"][0] < out["B"][0]
