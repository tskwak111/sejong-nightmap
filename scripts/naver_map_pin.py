"""Locate the visible NAVER search-pin tip; reject missing/ambiguous anchors."""
import numpy as np
from scipy.ndimage import label


def detect_pin(image, roi=(1750, 700, 2050, 1100)):
    x0, y0, x1, y1 = roi
    rgb = np.asarray(image).astype(float)
    patch = rgb[y0:y1, x0:x1, :3]
    red = ((patch[:, :, 0] > 180) & (patch[:, :, 1] > 65) &
           (patch[:, :, 1] < 180) & (patch[:, :, 2] < 170) &
           (patch[:, :, 0] - patch[:, :, 1] > 70))
    components, count = label(red)
    candidates = []
    for component in range(1, count + 1):
        ys, xs = np.where(components == component)
        if not 1500 < len(xs) < 12000:
            continue
        left, top, right, bottom = map(int, (xs.min(), ys.min(), xs.max(), ys.max()))
        width, height = right - left + 1, bottom - top + 1
        if not (50 <= width <= 110 and 60 <= height <= 140):
            continue
        if left == 0 or top == 0 or right == patch.shape[1]-1 or bottom == patch.shape[0]-1:
            continue
        cx = (left + right) / 2
        # The selected search pin has a white circular center and a pointed tail.
        if not np.all(patch[top + round(height*.35), round(cx)] > 240):
            continue
        tail = xs[ys >= bottom-2]
        if np.ptp(tail) > width*.2:
            continue
        tip_x = float(np.mean(tail)) + x0
        tip_y = bottom + y0
        # Include the visible white outline below the red tail, not its shadow.
        outline = []
        for y in range(tip_y+1, min(tip_y+16, rgb.shape[0])):
            if not np.all(rgb[y, round(tip_x), :3] > 240):
                break
            outline.append(y)
        if not 2 <= len(outline) <= 14:
            continue
        candidates.append({'redPixels': len(xs),
                           'redBounds': [left+x0, top+y0, right+x0+1, bottom+y0+1],
                           'redTailTip': [tip_x, tip_y],
                           'tip': [tip_x, outline[-1]],
                           'anchorIsScreenTipNotSurveyedWorldPoint': True})
    if len(candidates) != 1:
        raise ValueError(f'Expected one complete search pin; found {len(candidates)}')
    return candidates[0]
