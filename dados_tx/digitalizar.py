import numpy as np
from PIL import Image

def digitize(img, xpx, xval, ypx, yval, color, tol=60, xrange=None, exclude=None, grid_rows=(), grid_cols=(), dark=False):
    """Devolve (x, y) por coluna: mediana dos píxeis da cor dada."""
    im = np.array(Image.open(img).convert('RGB')).astype(int)
    if dark:
        mask = im.sum(2) < 150
    else:
        mask = (np.abs(im - np.array(color)).max(2) < tol)
    for (x0, x1, y0, y1) in (exclude or []):
        mask[y0:y1, x0:x1] = False
    for r in grid_rows:
        mask[max(r-1,0):r+2, :] = False
    for c in grid_cols:
        mask[:, max(c-1,0):c+2] = False
    ax = lambda px: xval[0] + (px - xpx[0]) * (xval[1] - xval[0]) / (xpx[1] - xpx[0])
    ay = lambda py: yval[0] + (py - ypx[0]) * (yval[1] - yval[0]) / (ypx[1] - ypx[0])
    xs, ys = [], []
    c0 = int(round(xpx[0] + (xrange[0] - xval[0]) * (xpx[1] - xpx[0]) / (xval[1] - xval[0])))
    c1 = int(round(xpx[0] + (xrange[1] - xval[0]) * (xpx[1] - xpx[0]) / (xval[1] - xval[0])))
    for c in range(c0, c1 + 1):
        lo, hi = int(min(ypx)), int(max(ypx)); rows = np.where(mask[lo:hi, c])[0]
        if len(rows):
            xs.append(ax(c)); ys.append(ay(np.median(rows) + lo))
    return np.array(xs), np.array(ys)
