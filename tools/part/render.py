"""Shaded orthographic render of a part (numpy z-buffer), with per-face colours.

Camera: az = direction of the camera around Z, measured from +X towards +Y
(0 = looking from +X, 90 = from +Y, -90 = from -Y "front", 180 = from -X);
el = height angle (0 = horizontal, 90 = straight down from +Z).
"""
import math
import numpy as np
from PIL import Image

COLORS = {"grey": (175, 178, 182), "gray": (175, 178, 182), "black": (45, 45, 48),
          "white": (235, 235, 230), "metal": (200, 200, 205), "silver": (200, 200, 205),
          "brass": (200, 165, 80), "copper": (190, 110, 70), "red": (200, 50, 45),
          "blue": (50, 90, 190), "green": (60, 150, 70), "yellow": (225, 195, 50),
          "orange": (230, 130, 40), "transparent": (190, 215, 230)}
DEFAULT = COLORS["grey"]


def _rgb(c):
    if isinstance(c, str) and c.startswith("#") and len(c) == 7:
        return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return COLORS.get(c, DEFAULT)


def face_colors(part, colored):
    """colored: list of (tool_solid, colour). Later entries win."""
    import cadquery as cq
    out = []
    tol = max(part.BoundingBox().DiagonalLength * 0.002, 0.01)
    for f in part.Faces():
        col = DEFAULT
        if colored:
            # a point that is really ON the face (Face.Center() of a cylinder
            # lies on its axis): centroid of the largest tessellation triangle
            try:
                vs, ts = f.tessellate(tol, 0.2)
                best = max(ts, key=lambda t: (vs[t[1]] - vs[t[0]]).cross(vs[t[2]] - vs[t[0]]).Length)
                c = (vs[best[0]] + vs[best[1]] + vs[best[2]]) * (1 / 3)
            except Exception:
                c = f.Center()
            for tool, name in colored:
                try:
                    if tool.isInside(c, 1e-3):
                        col = _rgb(name)
                except Exception:
                    pass
        out.append(col)
    return out


def camera(az, el):
    a, e = math.radians(az), math.radians(el)
    pos = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    d = -pos  # viewing direction
    up0 = np.array([0, 0, 1.0]) if abs(el) < 89 else np.array([-math.cos(a), -math.sin(a), 0.0])
    r = np.cross(d, up0)
    r /= np.linalg.norm(r)
    u = np.cross(r, d)
    return d, r, u


def render(part, colors, az=-60, el=25, size=600, bg=(255, 255, 255)):
    d, r, u = camera(az, el)
    bb = part.BoundingBox()
    tol = max(bb.DiagonalLength * 0.002, 0.01)
    V, T, C = [], [], []
    for fi, f in enumerate(part.Faces()):
        try:
            vs, ts = f.tessellate(tol, 0.2)
        except Exception:
            continue
        base = len(V)
        V += [(v.x, v.y, v.z) for v in vs]
        T += [(a + base, b + base, c + base) for a, b, c in ts]
        C += [colors[fi]] * len(ts)
    V = np.array(V)
    T = np.array(T)
    C = np.array(C, float)
    sx, sy, sz = V @ r, V @ u, V @ d
    margin = 0.06
    span = max(sx.max() - sx.min(), sy.max() - sy.min()) * (1 + 2 * margin)
    k = size / span
    px = (sx - (sx.max() + sx.min()) / 2) * k + size / 2
    py = size / 2 - (sy - (sy.max() + sy.min()) / 2) * k
    zb = np.full((size, size), np.inf)
    img = np.zeros((size, size, 3))
    img[:] = bg
    nb = np.zeros((size, size, 3))
    light = -d + 0.6 * u - 0.4 * r
    light /= np.linalg.norm(light)
    for (i, j, l), col in zip(T, C):
        a = V[j] - V[i]
        b = V[l] - V[i]
        n = np.cross(a, b)
        nn = np.linalg.norm(n)
        if nn == 0:
            continue
        n /= nn
        if n @ d > 0:
            n = -n
        shade = 0.38 + 0.62 * max(0.0, n @ light)
        xs, ys, zs = px[[i, j, l]], py[[i, j, l]], sz[[i, j, l]]
        x0, x1 = max(int(xs.min()), 0), min(int(xs.max()) + 1, size - 1)
        y0, y1 = max(int(ys.min()), 0), min(int(ys.max()) + 1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-12:
            continue
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        w2 = 1 - w0 - w1
        m = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not m.any():
            continue
        z = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        m &= z < sub
        sub[m] = z[m]
        img[y0:y1 + 1, x0:x1 + 1][m] = col * shade
        nb[y0:y1 + 1, x0:x1 + 1][m] = n
    # outline: depth jumps and creases
    fin = np.isfinite(zb)
    zf = np.where(fin, zb, zb[fin].max() + span if fin.any() else 0)
    edge = np.zeros_like(fin)
    jump = span * 0.01
    for ax in (0, 1):
        dz = np.abs(np.diff(zf, axis=ax)) > jump
        dn = np.sum(np.diff(nb, axis=ax) ** 2, axis=2) > 0.25
        e = dz | (dn & fin.take(range(1, size), axis=ax) & fin.take(range(size - 1), axis=ax))
        if ax == 0:
            edge[1:] |= e
        else:
            edge[:, 1:] |= e
    img[edge] = img[edge] * 0.25
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))
