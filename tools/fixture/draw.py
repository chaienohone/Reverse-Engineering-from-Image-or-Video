"""draw – TCVN-style A4 sheets (first-angle projection) with matplotlib.

All sheet coordinates are millimetres. Views come from OCC hidden-line removal.
"""
import math, textwrap
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Rectangle, Circle, Polygon
import cadquery as cq
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir
from OCP.BRepLib import BRepLib
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS

MM = 72 / 25.4                      # points per mm
LW_THICK, LW_THIN = 0.5 * MM, 0.25 * MM
PHANTOM = (0, (7, 1.5, 1, 1.5, 1, 1.5))
PART_FILL, PART_EDGE = "#ffd9b3", "#e07000"      # product: light-orange fill, orange outline
FONT = "DejaVu Sans"
# view name -> (direction toward viewer, screen-right direction). First-angle (TCVN/ISO E).
VIEWS = {"front": ((0, -1, 0), (1, 0, 0)), "top": ((0, 0, 1), (1, 0, 0)),
         "left": ((-1, 0, 0), (0, -1, 0)), "right": ((1, 0, 0), (0, 1, 0)),
         "back": ((0, 1, 0), (-1, 0, 0)), "bottom": ((0, 0, -1), (1, 0, 0)),
         "iso": ((1, -1, 1), (1, 1, 0))}
VIEW_NAMES = {"front": "Hình chiếu đứng", "top": "Hình chiếu bằng", "left": "Hình chiếu cạnh",
              "iso": "Hình chiếu trục đo"}
STD_SCALES = [(2, 1), (1, 1), (1, 2), (1, 2.5), (1, 4), (1, 5), (1, 10)]


def fs(h):
    return h * 3.6     # font size (pt) giving ~h mm capital height


def basis(name):
    n, x = VIEWS[name]
    n = np.array(n, float); n /= np.linalg.norm(n)
    x = np.array(x, float); x /= np.linalg.norm(x)
    y = np.cross(n, x)
    return n, x, y


def proj(name, p):
    n, x, y = basis(name)
    p = np.asarray(p, float)
    return np.array([p @ x, p @ y])


# ---------------------------------------------------------------- HLR
def _edges(shape, defl=0.05):
    out = []
    if shape is None or shape.IsNull():
        return out
    BRepLib.BuildCurves3d_s(shape, 1e-6)
    ex = TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge_s(ex.Current())
        try:
            c = BRepAdaptor_Curve(e)
            d = GCPnts_QuasiUniformDeflection(c, defl)
            if d.IsDone() and d.NbPoints() > 1:
                out.append(np.array([[d.Value(i).X(), d.Value(i).Y()] for i in range(1, d.NbPoints() + 1)]))
        except Exception:
            pass
        ex.Next()
    return out


def hlr(shape, view, hidden=False):
    n, x = VIEWS[view]
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*n), gp_Dir(*x))))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)
    vis = _edges(h.VCompound()) + _edges(h.OutLineVCompound())
    hid = (_edges(h.HCompound()) + _edges(h.OutLineHCompound())) if hidden else []
    return vis, hid


def extent(polys):
    if not polys:
        return np.array([0, 0, 1, 1.0])
    a = np.vstack(polys)
    return np.array([a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()])


# ---------------------------------------------------------------- sheet
class Sheet:
    MARGIN = 10                     # mm, same on every side

    SIZES = {"A4": (297, 210), "A3": (420, 297)}

    def __init__(self, landscape=True, size="A4"):
        self.size = size
        w, h = self.SIZES[size]
        self.W, self.H = (w, h) if landscape else (h, w)
        self.fig = plt.figure(figsize=(self.W / 25.4, self.H / 25.4))
        ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, self.W); ax.set_ylim(0, self.H); ax.set_aspect("equal"); ax.axis("off")
        self.ax = ax
        # frame centred on the sheet: equal 10 mm margin on all four sides
        m = self.MARGIN
        self.fx0, self.fy0, self.fx1, self.fy1 = m, m, self.W - m, self.H - m
        ax.add_patch(Rectangle((0, 0), self.W, self.H, fill=False, lw=0.1 * MM, ec="#bbbbbb"))
        ax.add_patch(Rectangle((self.fx0, self.fy0), self.fx1 - self.fx0, self.fy1 - self.fy0,
                               fill=False, lw=LW_THICK, ec="k"))

    def text(self, x, y, s, h=2.5, ha="left", va="baseline", **kw):
        kw.setdefault("color", "k")
        return self.ax.text(x, y, s, fontsize=fs(h), ha=ha, va=va, family=FONT, **kw)

    def line(self, pts, lw=LW_THIN, **kw):
        pts = np.asarray(pts)
        self.ax.plot(pts[:, 0], pts[:, 1], lw=lw, color=kw.pop("color", "k"), solid_capstyle="butt", **kw)

    def rect(self, x, y, w, h, lw=LW_THIN, **kw):
        self.ax.add_patch(Rectangle((x, y), w, h, fill=kw.pop("fill", False), lw=lw,
                                    ec=kw.pop("ec", "k"), **kw))

    def title_block(self, title, material="", scale="", sheet="1/1", number="", drawn="", date="",
                    subtitle=""):
        """Simplified TCVN 3821 title block 140 x 32 at the bottom-right corner."""
        x0, y0 = self.fx1 - 140, self.fy0
        T, t = LW_THICK, LW_THIN
        self.rect(x0, y0, 140, 32, lw=T)
        for i in range(1, 4):
            self.line([(x0, y0 + 8 * i), (x0 + 55, y0 + 8 * i)], lw=t)
        self.line([(x0 + 15, y0), (x0 + 15, y0 + 32)], lw=t)
        self.line([(x0 + 40, y0), (x0 + 40, y0 + 32)], lw=t)
        self.line([(x0 + 55, y0), (x0 + 55, y0 + 32)], lw=T)
        self.line([(x0 + 105, y0), (x0 + 105, y0 + 32)], lw=T)
        self.line([(x0 + 55, y0 + 12), (x0 + 105, y0 + 12)], lw=t)
        for i in range(1, 4):
            self.line([(x0 + 105, y0 + 8 * i), (x0 + 140, y0 + 8 * i)], lw=t)
        rows = [("Duyệt", "", ""), ("Kiểm tra", "", ""), ("Thiết kế", drawn, date), ("Vẽ", drawn, date)]
        for i, (a, b, c) in enumerate(rows):
            yy = y0 + 8 * i + 2.6
            self.text(x0 + 1.2, yy, a, 2.0)
            self.text(x0 + 16, yy, b, 2.0)
            self.text(x0 + 41, yy, c, 1.8)
        lines = textwrap.wrap(title, 20)
        hh = 3.2 if len(lines) == 1 else 2.8
        for k, l in enumerate(lines[:3]):
            self.text(x0 + 80, y0 + 23 - (k - (len(lines[:3]) - 1) / 2) * (hh + 1.6), l, hh,
                      ha="center", va="center", weight="bold")
        self.text(x0 + 80, y0 + 6, subtitle or number, 2.5, ha="center", va="center")
        r = [("Khổ", self.size), ("Tờ", sheet), ("Tỉ lệ", scale), ("Vật liệu", material)]
        for i, (a, b) in enumerate(r):
            yy = y0 + 8 * i + 2.6
            self.text(x0 + 106, yy, a, 1.8, color="#333333")
            self.text(x0 + 139, yy, b, 2.2, ha="right")
        return x0, y0

    def save(self, pdf):
        pdf.savefig(self.fig)
        plt.close(self.fig)

    def png(self, path, dpi=110):
        self.fig.savefig(path, dpi=dpi)


PRELIMINARY_TEXT = "SƠ BỘ – KÍCH THƯỚC ƯỚC LƯỢNG"


def stamp_preliminary(sheet):
    """Red diagonal stamp across the frame: drawing is not for manufacturing."""
    sheet.ax.text((sheet.fx0 + sheet.fx1) / 2, (sheet.fy0 + sheet.fy1) / 2, PRELIMINARY_TEXT,
                  fontsize=fs(9), ha="center", va="center", rotation=30, color="#d0021b",
                  alpha=0.35, weight="bold", family=FONT, zorder=20)


# ---------------------------------------------------------------- views
class View:
    """A projected view placed on the sheet: model (u,v) -> sheet (x,y)."""

    def __init__(self, sheet, name, origin_uv, sheet_xy, scale):
        self.s, self.name, self.k = sheet, name, scale
        self.o = np.asarray(origin_uv, float)
        self.xy = np.asarray(sheet_xy, float)

    def map(self, uv):
        return (np.asarray(uv, float) - self.o) * self.k + self.xy

    def p(self, p3):
        return self.map(proj(self.name, p3))

    def lines(self, polys, lw=LW_THICK, color="k", ls="-", z=3):
        segs = [self.map(p) for p in polys]
        self.s.ax.add_collection(LineCollection(segs, linewidths=lw, colors=color, linestyles=ls,
                                                zorder=z, capstyle="round"))


def tri_cache(shape):
    vs, ts = shape.tessellate(0.1, 0.3)
    P = np.array([[v.x, v.y, v.z] for v in vs])
    return P[np.array(ts)]


def fill_part(sheet, view, tri):
    """Flat-filled silhouette of the product in a view (drawn under the fixture lines)."""
    _, x, y = basis(view.name)
    uv = np.stack([tri @ x, tri @ y], axis=2)
    sheet.ax.add_collection(PolyCollection((uv - view.o) * view.k + view.xy, facecolors=PART_FILL,
                                           edgecolors=PART_FILL, linewidths=0.2, zorder=1.5))


def _num(v):
    return ("%g" % v).replace(".", ",")


def fit_scale(needs):
    """Largest scale that fits (non-standard allowed, so the views fill the space).
    Reductions are rounded to 1:n with n in 0.1 steps, enlargements to n:1."""
    k = min(av / max(m, 1e-6) for m, av in needs)
    if k >= 1:
        n = math.floor(k * 10 + 1e-6) / 10
        return n, "%s:1" % _num(n) if n != 1 else "1:1"
    n = math.ceil(10 / k - 1e-6) / 10
    return 1 / n, "1:%s" % _num(n)


def choose_scale(needs):
    """needs: list of (model_size, available_sheet_size). Largest TCVN scale that fits."""
    for a, b in STD_SCALES:
        k = a / b
        if all(m * k <= av for m, av in needs):
            return k, "%g:%g" % (a, b)
    return 0.05, "1:20"


def render_shaded(sheet, items, view, box, edges_shape=None, light=(0.35, -0.55, 0.75)):
    """Painter's-algorithm shaded render into sheet box (x,y,w,h). items=[(solid,color,alpha)]."""
    n, xv, yv = basis(view)
    polys, cols, depth = [], [], []
    L = np.array(light, float); L /= np.linalg.norm(L)
    for sol, col, alpha in items:
        vs, ts = sol.tessellate(0.15, 0.3)
        P = np.array([[v.x, v.y, v.z] for v in vs])
        T = np.array(ts)
        if len(T) == 0:
            continue
        tri = P[T]
        nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nn /= (np.linalg.norm(nn, axis=1)[:, None] + 1e-12)
        sh = 0.45 + 0.55 * np.clip(np.abs(nn @ L), 0, 1)
        rgb = np.array(matplotlib.colors.to_rgb(col))
        c = np.clip(rgb[None, :] * sh[:, None] + 0.04, 0, 1)
        uv = np.stack([tri @ xv, tri @ yv], axis=2)
        polys.append(uv); depth.append((tri @ n).mean(axis=1))
        cols.append(np.c_[c, np.full(len(c), alpha)])
    if not polys:
        return None
    U = np.concatenate(polys); D = np.concatenate(depth); C = np.concatenate(cols)
    o = np.argsort(D)
    U, C = U[o], C[o]
    mn, mx = U.reshape(-1, 2).min(0), U.reshape(-1, 2).max(0)
    x, y, w, h = box
    k = min(w / (mx[0] - mn[0]), h / (mx[1] - mn[1])) * 0.95
    off = np.array([x + w / 2, y + h / 2]) - (mn + mx) / 2 * k
    sheet.ax.add_collection(PolyCollection(U * k + off, facecolors=C, edgecolors=C, linewidths=0.15,
                                           zorder=2))
    if edges_shape is not None:
        vis, _ = hlr(edges_shape, view)
        sheet.ax.add_collection(LineCollection([p * k + off for p in vis], linewidths=0.25 * MM * 0.6,
                                               colors="#1a1a1a", zorder=3))
    return k, off


# ---------------------------------------------------------------- annotations
def arrow_head(sheet, tip, d, size=2.5, color="k", z=5):
    d = np.asarray(d, float); d /= (np.linalg.norm(d) + 1e-12)
    nrm = np.array([-d[1], d[0]])
    b = tip - d * size
    sheet.ax.add_patch(Polygon([tip, b + nrm * size * 0.18, b - nrm * size * 0.18], closed=True,
                               fc=color, ec=color, lw=0.1, zorder=z))


def dim_linear(sheet, p1, p2, off, text, h=2.5, horizontal=True):
    """Dimension between sheet points p1,p2 measured horizontally (or vertically), dim line offset."""
    p1, p2 = np.asarray(p1, float), np.asarray(p2, float)
    if horizontal:
        yl = max(p1[1], p2[1]) + off if off > 0 else min(p1[1], p2[1]) + off
        a, b = np.array([p1[0], yl]), np.array([p2[0], yl])
        for p, q in ((p1, a), (p2, b)):
            sheet.line([p + [0, np.sign(off) * 1.0], q + [0, np.sign(off) * 2.0]])
        mid = (a + b) / 2
        sheet.text(mid[0], mid[1] + 0.8, text, h, ha="center", va="bottom")
    else:
        xl = max(p1[0], p2[0]) + off if off > 0 else min(p1[0], p2[0]) + off
        a, b = np.array([xl, p1[1]]), np.array([xl, p2[1]])
        for p, q in ((p1, a), (p2, b)):
            sheet.line([p + [np.sign(off) * 1.0, 0], q + [np.sign(off) * 2.0, 0]])
        mid = (a + b) / 2
        sheet.text(mid[0] - 0.8, mid[1], text, h, ha="center", va="bottom", rotation=90)
    sheet.line([a, b])
    d = b - a
    if np.linalg.norm(d) > 1e-6:
        arrow_head(sheet, a, -d)
        arrow_head(sheet, b, d)


def locator_symbol(sheet, view, p3, dir3, label, color="#0b5cad"):
    """TCVN/ГОСТ-style support symbol: a 'V' whose apex touches the datum surface."""
    tip = view.p(p3)
    d2 = proj(view.name, dir3)
    ln = np.linalg.norm(d2)
    if ln < 0.35:                         # direction along the line of sight
        sheet.ax.add_patch(Circle(tip, 1.4, fill=False, lw=LW_THIN * 1.4, ec=color, zorder=6))
        sheet.ax.add_patch(Circle(tip, 0.35, color=color, zorder=6))
        sheet.text(tip[0] + 1.6, tip[1] + 1.2, label, 2.2, color=color, zorder=7, weight="bold")
        return
    d2 = d2 / ln                          # push direction (fixture -> part)
    back = -d2
    for s in (1, -1):
        c, sn = math.cos(math.radians(30 * s)), math.sin(math.radians(30 * s))
        r = np.array([back[0] * c - back[1] * sn, back[0] * sn + back[1] * c])
        sheet.line([tip, tip + r * 4.0], lw=LW_THIN * 1.6, color=color, zorder=6)
    lp = tip + back * 5.5
    sheet.text(lp[0], lp[1], label, 2.2, ha="center", va="center", color=color, weight="bold", zorder=7)


def clamp_symbol(sheet, view, p3, dir3, label, color="#c0392b"):
    tip = view.p(p3)
    d2 = proj(view.name, dir3)
    ln = np.linalg.norm(d2)
    if ln < 0.35:
        sheet.ax.add_patch(Circle(tip, 1.6, fill=False, lw=LW_THIN * 1.6, ec=color, zorder=6))
        sheet.line([tip + [-1.1, -1.1], tip + [1.1, 1.1]], lw=LW_THIN * 1.4, color=color, zorder=6)
        sheet.line([tip + [-1.1, 1.1], tip + [1.1, -1.1]], lw=LW_THIN * 1.4, color=color, zorder=6)
        sheet.text(tip[0] + 1.9, tip[1] - 3.2, label, 2.2, color=color, weight="bold", zorder=7)
        return
    d2 = d2 / ln
    tail = tip - d2 * 9
    sheet.line([tail, tip - d2 * 2.4], lw=LW_THICK * 1.1, color=color, zorder=6)
    arrow_head(sheet, tip, d2, 2.6, color, z=6)
    lp = tail - d2 * 2.2
    sheet.text(lp[0], lp[1], label, 2.2, ha="center", va="center", color=color, weight="bold", zorder=7)


def balloon(sheet, anchor, pos, num, r=3.2):
    anchor, pos = np.asarray(anchor, float), np.asarray(pos, float)
    d = anchor - pos
    L = np.linalg.norm(d)
    start = pos + d / L * r if L > r else pos
    sheet.line([start, anchor], lw=LW_THIN)
    sheet.ax.add_patch(Circle(anchor, 0.5, color="k", zorder=6))
    sheet.ax.add_patch(Circle(pos, r, fc="white", ec="k", lw=LW_THIN, zorder=6))
    sheet.text(pos[0], pos[1], str(num), 2.8, ha="center", va="center", zorder=7)


def paragraph(sheet, x, y, w, text, h=2.2, bullet=None, lead=1.45, color="k", weight="normal"):
    """Wrapped text block; returns the new y below it."""
    chars = max(10, int(w / (h * 0.70)))
    first = True
    for line in textwrap.wrap(text, chars - (2 if bullet else 0)):
        pre = (bullet + " ") if (bullet and first) else ("  " if bullet else "")
        sheet.text(x, y, pre + line, h, color=color, weight=weight)
        y -= h * lead
        first = False
    return y


def table(sheet, x, y_top, cols, rows, h=2.2, row_h=5.0, header=True, bold_last=False):
    """cols=[(title,width,align)]; rows=list of lists. Draws downward from y_top; returns bottom y."""
    W = sum(c[1] for c in cols)
    allrows = ([[c[0] for c in cols]] if header else []) + rows
    y = y_top
    for ri, r in enumerate(allrows):
        y1 = y - row_h
        lw = LW_THICK if (header and ri == 0) else LW_THIN
        sheet.rect(x, y1, W, row_h, lw=LW_THIN)
        cx = x
        for ci, (cell, (t, w, al)) in enumerate(zip(r, cols)):
            if ci:
                sheet.line([(cx, y), (cx, y1)], lw=LW_THIN)
            tx = cx + (w / 2 if al == "c" else (w - 1 if al == "r" else 1))
            bold = (header and ri == 0) or (bold_last and ri == len(allrows) - 1)
            s = str(cell)
            maxc = max(3, int(w / (h * 0.6)))
            if len(s) > maxc:
                s = s[:maxc - 1] + "…"
            sheet.text(tx, y1 + row_h / 2, s, h, ha={"c": "center", "r": "right", "l": "left"}[al],
                       va="center", weight="bold" if bold else "normal")
            cx += w
        y = y1
    sheet.rect(x, y, W, y_top - y, lw=LW_THICK)
    return y
