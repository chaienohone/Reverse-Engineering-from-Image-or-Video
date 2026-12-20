"""partlib - tiny feature-based modeller on top of CadQuery/OpenCascade.

A part is a JSON spec: an ordered list of features. Every shape feature is
built in a LOCAL frame (local +Z = "axis", base face at local z=0, centred on
local XY) and then placed at world point "at". Shapes always extend from "at"
along "axis" by their height/depth.
"""
import math
import cadquery as cq

AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0),
        "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}
BIG = 10000.0


def _vec(v):
    return cq.Vector(*v)


def make_plane(at=(0, 0, 0), axis="+Z", rot=0.0, xdir=None):
    n = _vec(AXES[axis] if isinstance(axis, str) else axis).normalized()
    # default local X: world X, unless axis is along X -> world Y
    if xdir is not None:
        xd = _vec(AXES[xdir] if isinstance(xdir, str) else xdir)
    else:
        xd = cq.Vector(0, 1, 0) if abs(n.x) > 0.9 else cq.Vector(1, 0, 0)
    xd = (xd - n * xd.dot(n)).normalized()
    if rot:
        a = math.radians(rot)
        yd = n.cross(xd)
        xd = xd * math.cos(a) + yd * math.sin(a)
    return cq.Plane(origin=_vec(at), xDir=xd, normal=n)


def _norm(shape):
    sols = shape.Solids()
    return sols[0] if len(sols) == 1 else shape


def _h(f, part_size):
    """height of a shape; cut features may use 'depth' and 'thru'."""
    h = f.get("h", f.get("depth", "thru"))
    return part_size if h == "thru" else h


def _base_solid(f, pl, part_size):
    s = f["shape"]
    if "h" not in f and s not in ("box", "hole", "revolve"):
        f = dict(f, h=_h(f, part_size))
    wp = cq.Workplane(pl)
    if s == "box":
        a, b, h = (list(f["size"]) + [None])[:3]
        h = _h({"h": h if h is not None else f.get("depth", "thru")}, part_size)
        r = f.get("r", 0)
        if r:
            sk = cq.Sketch().rect(a, b).vertices().fillet(r)
            return wp.placeSketch(sk).extrude(h).val()
        return wp.rect(a, b).extrude(h).val()
    if s == "cyl":
        return wp.circle(f["d"] / 2).extrude(f["h"]).val()
    if s == "tube":
        return wp.circle(f["d"] / 2).circle(f["d_in"] / 2).extrude(f["h"]).val()
    if s == "cone":
        return cq.Solid.makeCone(f["d1"] / 2, f["d2"] / 2, f["h"],
                                 pl.origin, pl.zDir)
    if s == "slot":
        return wp.slot2D(f["length"], f["width"]).extrude(f["h"]).val()
    if s == "poly":
        return wp.polyline([tuple(p) for p in f["pts"]]).close().extrude(f["h"]).val()
    if s == "sector":  # annular sector (d_in=0 -> pie), angles in local plane
        a0, span = f.get("a0", 0), f.get("span", 90)
        ro, ri = f["d"] / 2, f.get("d_in", 0) / 2
        n = max(8, int(span / 5))
        outer = [(ro * math.cos(math.radians(a0 + span * i / n)),
                  ro * math.sin(math.radians(a0 + span * i / n))) for i in range(n + 1)]
        if ri > 0:
            inner = [(ri * math.cos(math.radians(a0 + span * i / n)),
                      ri * math.sin(math.radians(a0 + span * i / n))) for i in range(n, -1, -1)]
        else:
            inner = [(0, 0)]
        am = math.radians(a0 + span / 2)
        mid_o = (ro * math.cos(am), ro * math.sin(am))
        w = (cq.Workplane(pl).moveTo(*outer[0])
             .threePointArc(mid_o, outer[-1]))
        if ri > 0:
            mid_i = (ri * math.cos(am), ri * math.sin(am))
            w = w.lineTo(*inner[0]).threePointArc(mid_i, inner[-1])
        else:
            w = w.lineTo(0, 0)
        return w.close().extrude(f["h"]).val()
    if s == "star":  # n teeth/lobes/splines between d_in and d
        n, ro, ri = f["n"], f["d"] / 2, f["d_in"] / 2
        tw = f.get("tooth", 0.5)  # fraction of pitch at outer diameter
        pts = []
        for i in range(n):
            a = 2 * math.pi * i / n
            hp = math.pi / n
            for ang, rad in ((a - hp, ri), (a - hp * tw, ro), (a + hp * tw, ro)):
                pts.append((rad * math.cos(ang), rad * math.sin(ang)))
        return wp.polyline(pts).close().extrude(f["h"]).val()
    if s == "revolve":
        n2 = pl.xDir.cross(pl.zDir)  # profile plane: x=radius, y=axis
        p2 = cq.Plane(origin=pl.origin, xDir=pl.xDir, normal=n2)
        return (cq.Workplane(p2).polyline([tuple(p) for p in f["pts"]]).close()
                .revolve(360, (0, 0, 0), (0, 1, 0)).val())
    if s == "hole":
        d = f["d"]
        depth = f.get("depth", "thru")
        depth = part_size if depth == "thru" else depth
        eps = 0.05  # start slightly outside the surface -> clean boolean
        p0 = cq.Plane(origin=pl.origin - pl.zDir * eps, xDir=pl.xDir, normal=pl.zDir)
        sol = cq.Workplane(p0).circle(d / 2).extrude(depth + eps).val()
        if "cbore" in f:
            dc, hc = f["cbore"]
            sol = sol.fuse(cq.Workplane(p0).circle(dc / 2).extrude(hc + eps).val())
        if "csk" in f:
            dk = f["csk"]
            hk = (dk - d) / 2
            sol = sol.fuse(cq.Solid.makeCone(dk / 2 + eps, d / 2, hk + eps,
                                             p0.origin, pl.zDir))
        return sol
    raise ValueError(f"unknown shape '{s}'")


def _placements(f):
    """Yield (at, axis, rot) for the feature and its array / mirror copies."""
    at = f.get("at", [0, 0, 0])
    axis = f.get("axis", "+Z")
    rot = f.get("rot", 0)
    xdir = f.get("xdir")
    if isinstance(xdir, str):
        xdir = AXES[xdir]
    pl = make_plane(at, axis, rot, xdir)
    pts = [_vec(at)]
    arr = f.get("array")
    if arr:
        if "circ" in arr:
            n, r, a0 = arr["circ"], arr["r"], arr.get("a0", 0)
            span = arr.get("span", 360)
            step = span / n if span == 360 else span / max(n - 1, 1)
            pts = []
            for i in range(n):
                a = math.radians(a0 + i * step)
                pts.append(pl.origin + pl.xDir * (r * math.cos(a)) + pl.yDir * (r * math.sin(a)))
        elif "lin" in arr:
            nx, ny = (arr["lin"] + [1])[:2] if isinstance(arr["lin"], list) else (arr["lin"], 1)
            dx, dy = (arr["step"] + [0])[:2] if isinstance(arr["step"], list) else (arr["step"], 0)
            pts = [pl.origin + pl.xDir * (i * dx) + pl.yDir * (j * dy)
                   for i in range(nx) for j in range(ny)]
    out = [(p, axis, rot, xdir) for p in pts]
    for m in f.get("mirror", []):  # "YZ" mirrors x, "XZ" mirrors y, "XY" mirrors z
        idx = {"YZ": 0, "XZ": 1, "XY": 2}[m]
        extra = []
        for p, ax, r, xd in out:
            q = [p.x, p.y, p.z]
            q[idx] = -q[idx]
            av = list(AXES[ax] if isinstance(ax, str) else ax)
            av[idx] = -av[idx]
            xm = None
            if xd is not None:
                xm = list(xd)
                xm[idx] = -xm[idx]
            extra.append((cq.Vector(*q), av, -r, xm))
        out += extra
    return out


def _boolean(part, tools, op):
    """fuse/cut with OCC fuzzy tolerance + sanity check (OCC can fail silently)."""
    v0 = part.Volume()
    for tol in (1e-4, 1e-3, None):
        try:
            r = part.fuse(*tools, tol=tol) if op == "add" else part.cut(*tools, tol=tol)
            r = r.clean()
            v = r.Volume()
            ok = r.isValid() and (v >= v0 * 0.999 if op == "add" else 0 < v <= v0 * 1.001)
            if ok:
                return r
        except Exception:
            pass
    raise RuntimeError("boolean failed (feature overlaps badly / coplanar faces)")


def build(spec, log=print):
    part = None
    warnings = []
    colored = []
    for i, f in enumerate(spec["features"]):
        op = f.get("op", "add")
        tag = f"#{i} {op} {f.get('shape', '')} {f.get('name', '')}".strip()
        try:
            if op in ("add", "cut"):
                size = BIG
                if part is not None:
                    bb = part.BoundingBox()
                    size = bb.DiagonalLength * 1.5 + 1
                tools = [_base_solid(f, make_plane(p, ax, r, xd), size)
                         for p, ax, r, xd in _placements(f)]
                if f.get("color") and op == "add":
                    colored += [(t, f["color"]) for t in tools]
                tool = tools[0] if len(tools) == 1 else cq.Compound.makeCompound(tools)
                if part is None:
                    if op != "add":
                        raise ValueError("first feature must be op=add")
                    part = tools[0].fuse(*tools[1:], tol=1e-4).clean() if len(tools) > 1 else tool
                else:
                    part = _boolean(part, tools, op)
            elif op == "shell":
                sel = " or ".join(f"{'>' if a[0] == '+' else '<'}{a[1]}"
                                  for a in f.get("open", ["+Z"]))
                part = cq.Workplane().add(part).faces(sel).shell(-f["t"]).val()
            elif op in ("fillet", "chamfer"):
                wp = cq.Workplane().add(part).edges(f["sel"])
                part = (wp.fillet(f["r"]) if op == "fillet" else wp.chamfer(f["r"])).val()
            else:
                raise ValueError(f"unknown op '{op}'")
            part = _norm(part)
        except Exception as e:  # keep going: a skipped detail is better than no part
            msg = f"SKIPPED {tag}: {type(e).__name__}: {str(e)[:120]}"
            warnings.append(msg)
            log(msg)
    if part is None:
        raise RuntimeError("no solid was built")
    solids = part.Solids()
    if len(solids) > 1:
        warnings.append(f"result has {len(solids)} separate solids (features not touching?)")
    if not part.isValid():
        warnings.append("result shape is not valid (check overlapping/coplanar features)")
    return part, warnings, colored
