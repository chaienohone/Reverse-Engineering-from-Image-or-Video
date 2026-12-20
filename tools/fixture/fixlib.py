"""fixlib – build fixture components from a JSON spec (CadQuery).

Every component lives in the WORKPIECE coordinate system, so the exported
STEP files drop into a Solid Edge assembly at the origin and line up with the
part STEP without any mates.
"""
import math, copy, itertools
import cadquery as cq

AXES = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0),
        "+Z": (0, 0, 1), "-Z": (0, 0, -1)}
COLORS = {"steel": "#9aa3ad", "alu": "#cdd2d8", "black": "#3a3e44", "red": "#c0392b",
          "blue": "#3d6fb6", "orange": "#e08a2c", "green": "#4c9a5a", "yellow": "#e3c13b",
          "brass": "#c9a646", "dark": "#5b6168", "white": "#f2f2f2"}
# DIN 912 / ISO 4762 socket head cap screws: M -> (head d, head k, clearance d, tap drill)
SHCS = {3: (5.5, 3, 3.4, 2.5), 4: (7, 4, 4.5, 3.3), 5: (8.5, 5, 5.5, 4.2), 6: (10, 6, 6.6, 5.0),
        8: (13, 8, 9.0, 6.8), 10: (16, 10, 11.0, 8.5), 12: (18, 12, 13.5, 10.2)}
THRU = 4000.0


def V(a):
    if a is None:
        return None
    if isinstance(a, str):
        return cq.Vector(*AXES[a])
    return cq.Vector(*[float(x) for x in a])


def make_plane(at=(0, 0, 0), axis="+Z", xdir=None, rot=0.0):
    z = V(axis).normalized()
    if xdir is None:
        ref = cq.Vector(1, 0, 0) if abs(z.x) < 0.9 else cq.Vector(0, 1, 0)
    else:
        ref = V(xdir)
    x = ref - z * ref.dot(z)
    if x.Length < 1e-6:
        raise ValueError("xdir is parallel to axis")
    x = x.normalized()
    if rot:
        a = math.radians(rot)
        x = x * math.cos(a) + z.cross(x) * math.sin(a)
    return cq.Plane(origin=V(at or (0, 0, 0)), xDir=x, normal=z)


def place(shape, pl):
    return shape.moved(cq.Location(pl))


# ---------------------------------------------------------------- local shapes
def _ext(wp, h, z0=0.0):
    s = wp.extrude(h).val()
    return s.translate(cq.Vector(0, 0, z0)) if z0 else s


def local_shape(f):
    """Solid in local frame: base on z=0, extends +Z (h) – or centred for 'thru'."""
    s = f["shape"]
    h = f.get("h", f.get("depth", 10))
    z0 = 0.0
    if h == "thru":
        h, z0 = THRU, -THRU / 2
    wp = cq.Workplane("XY")
    if s == "box":
        a, b, hh = f["size"]
        if h == THRU:
            hh = THRU
        w = wp.rect(a, b)
        sol = _ext(w, hh, z0)
        r = f.get("r", 0)
        if r:
            sol = cq.Workplane().add(sol).edges("|Z").fillet(r).val()
        return sol
    if s == "cyl":
        return _ext(wp.circle(f["d"] / 2), h, z0)
    if s == "tube":
        return _ext(wp.circle(f["d"] / 2).circle(f["d_in"] / 2), h, z0)
    if s == "cone":
        return cq.Solid.makeCone(f["d1"] / 2, f["d2"] / 2, h)
    if s == "poly":
        return _ext(wp.polyline([tuple(p) for p in f["pts"]]).close(), h, z0)
    if s == "slot":
        return _ext(wp.slot2D(f["length"], f["width"]), h, z0)
    if s == "hole":
        d = f["d"]
        dep = f.get("depth", "thru")
        if dep == "thru":
            sol = _ext(wp.circle(d / 2), THRU, -THRU / 2)
        else:
            sol = _ext(wp.circle(d / 2), dep + 0.5, -0.5)
        if "cbore" in f:
            D, hc = f["cbore"]
            sol = sol.fuse(_ext(cq.Workplane("XY").circle(D / 2), hc + 50, -50))
        if "csk" in f:
            D = f["csk"]
            sol = sol.fuse(cq.Solid.makeCone(D / 2, d / 2, (D - d) / 2)).fuse(
                _ext(cq.Workplane("XY").circle(D / 2), 50, -50))
        return sol
    raise ValueError("unknown shape " + s)


def feature_solids(f):
    pl = make_plane(f.get("at", (0, 0, 0)), f.get("axis", "+Z"), f.get("xdir"), f.get("rot", 0))
    base = local_shape(f)
    out = []
    arr = f.get("array")
    offs = [(0.0, 0.0)]
    if arr and "lin" in arr:
        nx, ny = arr["lin"]
        dx, dy = arr.get("step", [0, 0])
        offs = [(i * dx, j * dy) for i in range(nx) for j in range(ny)]
    if arr and "circ" in arr:
        n, r, a0 = arr["circ"], arr["r"], arr.get("a0", 0)
        offs = [(r * math.cos(math.radians(a0 + 360 * k / n)), r * math.sin(math.radians(a0 + 360 * k / n)))
                for k in range(n)]
    for ox, oy in offs:
        out.append(place(base.translate(cq.Vector(ox, oy, 0)), pl))
    for m in f.get("mirror", []):
        out += [s.mirror(m) for s in out]
    return out


def build_features(feats):
    res = None
    for f in feats:
        op = f.get("op", "add")
        if op in ("fillet", "chamfer"):
            try:
                w = cq.Workplane().add(res).edges(f.get("sel", "|Z"))
                res = (w.fillet(f["r"]) if op == "fillet" else w.chamfer(f["r"])).val()
            except Exception as e:  # noqa
                print("WARN %s skipped: %s" % (op, e))
            continue
        for s in feature_solids(f):
            if res is None:
                res = s
            elif op == "add":
                res = res.fuse(s)
            else:
                res = res.cut(s)
    return res.clean() if res is not None else None


# ---------------------------------------------------------------- macros
# Each macro builds geometry in a LOCAL frame (origin = 'at', +Z = 'axis')
# and returns (solid_local, [(host_ids, cut_local)], info_dict_local)

def _cyl(d, z0, z1):
    return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).val().translate(cq.Vector(0, 0, z0))


def _box(x0, x1, y0, y1, z0, z1):
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def _hosts(c):
    h = c.get("host", [])
    return [h] if isinstance(h, str) else list(h)


def m_rest_pad(c):
    """Flat rest button (DIN 6321 style). at = contact point on part, axis = toward part."""
    d, h = c.get("d", 10), c.get("h", 6)
    sd, sl = c.get("shank_d", round(d * 0.6)), c.get("shank_l", 8)
    head = _cyl(d, -h, 0)
    try:
        head = cq.Workplane().add(head).faces(">Z").edges().chamfer(min(0.5, h / 6)).val()
    except Exception:
        pass
    sol = head.fuse(_cyl(sd, -h - sl, -h))
    return sol, [(_hosts(c), _cyl(sd, -h - sl, -h))], {"host_face_offset": -h}


def _pin_body(c):
    d, l = c["d"], c.get("l", 6)
    sd, sl = c.get("shank_d", d), c.get("shank_l", max(8, round(1.5 * c.get("shank_d", d))))
    ch = min(1.0, l / 4, d / 4)
    tip = _cyl(d, 0, l - ch).fuse(cq.Solid.makeCone(d / 2, d / 2 - ch, ch, cq.Vector(0, 0, l - ch)))
    collar = c.get("collar")  # [D, h] shoulder sitting on host top face
    if collar:
        tip = tip.translate(cq.Vector(0, 0, collar[1])).fuse(_cyl(collar[0], 0, collar[1]))
    return tip, _cyl(sd, -sl, 0), sd, sl


def m_pin_round(c):
    """Locating pin. at = pin axis on host top face, axis = outward (into part hole)."""
    tip, shank, sd, sl = _pin_body(c)
    return tip.fuse(shank), [(_hosts(c), _cyl(sd, -sl, 0))], {}


def m_pin_diamond(c):
    """Diamond (relieved) pin. xdir = direction toward the round pin (relieved there)."""
    tip, shank, sd, sl = _pin_body(c)
    d = c["d"]
    b = c.get("b", max(1.0, round(d * 0.3, 1)))
    keep = _box(-b / 2, b / 2, -d, d, 0.001, 500)
    low = _box(-d, d, -d, d, -1, (c.get("collar") or [0, 0])[1] + 0.001)
    tip = tip.intersect(keep.fuse(low))
    return tip.fuse(shank), [(_hosts(c), _cyl(sd, -sl, 0))], {}


def m_bush(c):
    """Locating bush (cốc định vị) for a boss/stud on the part. at = axis on host top
    face, axis = outward. slot>0 -> bore elongated along xdir (anti-rotation bush)."""
    D, bore, h, sl = c.get("D", 12), c["bore"], c.get("h", 4), c.get("shank_l", 10)
    sol = _cyl(D, -sl, h)
    slot = c.get("slot", 0)
    if slot:
        cut = cq.Workplane("XY").slot2D(bore + slot, bore).extrude(h + sl + 2).val().translate(
            cq.Vector(0, 0, -sl - 1))
    else:
        cut = _cyl(bore, -sl - 1, h + 1)
    ch = c.get("lead", 0.3)
    cut = cut.fuse(cq.Solid.makeCone(bore / 2, bore / 2 + ch, ch, cq.Vector(0, 0, h - ch)))
    return sol.cut(cut), [(_hosts(c), _cyl(D, -sl, 0))], {}


def m_toggle_v(c):
    """Vertical hold-down toggle clamp (Destaco 2xx / GH-101 style), closed position.
    at = contact point, axis = clamping force direction, xdir = from contact to clamp body."""
    sp, reach, mh = c.get("spindle_l", 30), c.get("reach", 40), c.get("mount_h", 32)
    aw = c.get("arm_w", 12)
    zm = -sp + mh                       # mounting face (local z, + = force dir)
    parts = [_cyl(c.get("cap_d", 12), -4, 0), _cyl(8, -sp - 4, -4),
             _box(-8, reach + 6, -aw / 2, aw / 2, -sp - 8, -sp),
             _box(reach - 12, reach + 12, -12, 12, -sp - 14, zm - 3),
             _box(reach - 20, reach + 20, -16, 16, zm - 3, zm)]
    handle = cq.Workplane("XZ").polyline([(reach + 4, -sp - 12), (reach + 12, -sp - 18),
                                          (reach + 52, -sp - 34), (reach + 48, -sp - 41),
                                          (reach + 2, -sp - 16)]).close().extrude(5, both=True).val()
    sol = parts[0]
    for p in parts[1:] + [handle]:
        sol = sol.fuse(p)
    info = {"mount_center": (reach, 0, zm), "mount_normal": (0, 0, 1),
            "mount_size": "40x32", "screws": "4×M5 (theo catalogue)"}
    return sol.clean(), [], info


def m_toggle_h(c):
    """Horizontal push toggle clamp (Destaco 6xx / GH-301 style), extended position.
    at = contact point, axis = push direction, xdir = 'up' (normal of mounting face, away from it)."""
    st, bl, ah = c.get("stroke_l", 20), c.get("body_l", 55), c.get("ax_h", 16)
    pd = c.get("pad_d", 14)
    z1 = -5 - st
    parts = [_cyl(pd, -5, 0), _cyl(10, z1, -5), _cyl(18, z1 - 12, z1),
             _box(-ah, 10, -11, 11, z1 - bl, z1 - 12 + 0.01),
             _box(-ah, -ah + 4, -20, 20, z1 - bl, z1 - 4),
             _box(8, 48, -5, 5, z1 - bl, z1 - bl + 10)]
    sol = parts[0]
    for p in parts[1:]:
        sol = sol.fuse(p)
    info = {"mount_center": (-ah, 0, z1 - bl / 2 - 2), "mount_normal": (-1, 0, 0),
            "mount_size": "%dx40" % (bl - 4), "screws": "4×M5 (theo catalogue)"}
    return sol.clean(), [], info


def m_pull_stud(c):
    """Zero-point pull stud (chốt kéo). at = on base-plate bottom face, axis = outward (down)."""
    # threads are modelled at major diameter in a hole of the same size (cosmetic thread),
    # so the assembly shows no false interference in Solid Edge
    M = c.get("M", 10)
    tl = c.get("thread_l", 10)
    d = c.get("d", 20)
    sol = _cyl(d, -4, 6).fuse(_cyl(d * 0.65, 6, 14)).fuse(_cyl(d * 0.85, 14, 21)).fuse(
        cq.Solid.makeCone(d * 0.425, d * 0.3, 4, cq.Vector(0, 0, 21))).fuse(_cyl(M, -4 - tl, -4))
    cuts = _cyl(d, -4, 0).fuse(_cyl(M, -4 - tl - 2, -4))
    return sol.clean(), [(_hosts(c), cuts)], {}


def m_shcs(c):
    """Socket head cap screw. at = under-head bearing point, axis = into material.
    host = threaded component(s); thru = clamped component(s) (clearance + optional cbore)."""
    M, L = c["M"], c["L"]
    dk, k, dc, td = SHCS[M]
    sol = _cyl(dk, -k, 0).cut(cq.Workplane("XY").polygon(6, M * 0.9).extrude(k * 0.6).val().translate(
        cq.Vector(0, 0, -k))).fuse(_cyl(M, 0, L))
    cuts = [(_hosts(c), _cyl(M, 0, L + 2))]          # cosmetic thread: hole at major dia
    thru = c.get("thru", [])
    thru = [thru] if isinstance(thru, str) else thru
    if thru:
        cl = _cyl(dc, -200, L)
        if c.get("sunk"):
            cl = cl.fuse(_cyl(dk + 1, -200, 0))
        cuts.append((thru, cl))
    return sol.clean(), cuts, {}


def m_dowel(c):
    """Dowel pin ISO 8734. at = start point, axis = along pin."""
    d, L = c["d"], c["L"]
    sol = _cyl(d, 0, L)
    return sol, [(_hosts(c), _cyl(d, 0, L))], {}


MACROS = {"rest_pad": m_rest_pad, "pin_round": m_pin_round, "pin_diamond": m_pin_diamond,
          "bush": m_bush, "toggle_v": m_toggle_v, "toggle_h": m_toggle_h,
          "pull_stud": m_pull_stud, "shcs": m_shcs, "dowel": m_dowel}


# ---------------------------------------------------------------- assembly build
def _mirror_info(info, p):
    if not info:
        return info
    out = dict(info)
    idx = {"YZ": 0, "XZ": 1, "XY": 2}[p]
    for k in ("mount_center", "mount_normal"):
        if k in out:
            v = list(out[k])
            v[idx] = -v[idx]
            out[k] = tuple(v)
    return out


def build(fx):
    """fx: dict with 'components'. Returns list of instance dicts."""
    insts, cuts_todo = [], []
    for c in fx["components"]:
        if "kind" in c:
            pl = make_plane(c.get("at", (0, 0, 0)), c.get("axis", "+Z"), c.get("xdir"), c.get("rot", 0))
            sol_l, cuts_l, info_l = MACROS[c["kind"]](c)
            sol = place(sol_l, pl)
            cuts = [(h, place(s, pl)) for h, s in cuts_l]
            info = {}
            if "mount_center" in info_l:
                mc = pl.toWorldCoords(info_l["mount_center"])
                n = info_l["mount_normal"]
                nw = pl.xDir * n[0] + pl.yDir * n[1] + pl.zDir * n[2]
                info = dict(info_l, mount_center=(mc.x, mc.y, mc.z), mount_normal=(nw.x, nw.y, nw.z))
        else:
            sol, cuts, info = build_features(c["features"]), [], {}
        variants = [(sol, cuts, info)]
        for p in c.get("mirror", []):
            variants += [(s.mirror(p), [(h, cs.mirror(p)) for h, cs in cu], _mirror_info(inf, p))
                         for s, cu, inf in variants]
        for k, (s, cu, inf) in enumerate(variants):
            insts.append({"id": c["id"], "inst": k + 1, "n_inst": len(variants), "spec": c,
                          "solid": s, "info": inf})
            cuts_todo += cu
    by_id = {}
    for it in insts:
        by_id.setdefault(it["id"], []).append(it)
    for hosts, cs in cuts_todo:
        for h in hosts:
            if h not in by_id:
                print("WARN host '%s' not found" % h)
                continue
            for it in by_id[h]:
                if _bb_overlap(it["solid"], cs):
                    it["solid"] = it["solid"].cut(cs).clean()
    return insts


def _bb_overlap(a, b, tol=0.01):
    A, B = a.BoundingBox(), b.BoundingBox()
    return not (A.xmax < B.xmin - tol or B.xmax < A.xmin - tol or A.ymax < B.ymin - tol or
                B.ymax < A.ymin - tol or A.zmax < B.zmin - tol or B.zmax < A.zmin - tol)


def color_of(it):
    c = it["spec"].get("color")
    if c is None:
        c = "alu" if it["spec"].get("type", "make") == "make" else "dark"
    return COLORS.get(c, c)


# ---------------------------------------------------------------- checks
def _pt_dist(p, shape):
    return cq.Vertex.makeVertex(*p).distance(shape)


def check(insts, part, fx, base=None):
    msgs = []
    if part is not None:
        for it in insts:
            if not _bb_overlap(it["solid"], part, 0.0):
                continue
            try:
                v = it["solid"].intersect(part).Volume()
            except Exception:
                v = 0
            if v > 0.01:
                msgs.append("ERROR  %s#%d giao cắt chi tiết %.2f mm3" % (it["id"], it["inst"], v))
    pairs = 0
    for a, b in itertools.combinations(insts, 2):
        if not _bb_overlap(a["solid"], b["solid"], 0.0):
            continue
        try:
            v = a["solid"].intersect(b["solid"]).Volume()
        except Exception:
            v = 0
        if v > 0.5:
            pairs += 1
            msgs.append("WARN   %s#%d chồng lấn %s#%d %.1f mm3" % (a["id"], a["inst"], b["id"], b["inst"], v))
    allfix = cq.Compound.makeCompound([it["solid"] for it in insts])
    for kind in ("locators", "clamps"):
        for L in fx.get(kind, []):
            p = L["at"]
            dp = _pt_dist(p, part) if part is not None else 0
            df = _pt_dist(p, allfix)
            lvl = "OK    " if dp < 0.2 and (df < 0.3 or kind == "clamps") else "ERROR "
            msgs.append("%s %s %s: cách chi tiết %.2f, cách đồ gá %.2f" % (lvl, kind[:-1], L["label"], dp, df))
    for it in insts:
        inf = it["info"]
        if "mount_center" in inf:
            mc, n = cq.Vector(*inf["mount_center"]), cq.Vector(*inf["mount_normal"])
            q = mc + n * 0.5
            ok = any(o is not it and o["solid"].isInside(q, 0.01) for o in insts)
            msgs.append("%s mặt lắp %s#%d tại (%.1f, %.1f, %.1f) pháp tuyến (%.0f,%.0f,%.0f)%s" % (
                "OK    " if ok else "WARN  ", it["id"], it["inst"], mc.x, mc.y, mc.z, n.x, n.y, n.z,
                "" if ok else " – chưa có đế/khối đỡ"))
    if base is not None:
        msgs += cog_check(base, fx, "[nền]")
        msgs += cog_check(part, fx, "[cụm]")
    else:
        msgs += cog_check(part, fx)
    return msgs


def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]          # counter-clockwise


def cog_check(part, fx, tag=""):
    """Clamp-free fixtures rely on gravity: the part's centre of mass (XY) must lie inside
    the polygon of the upward (+Z) support points, else the part tips over when placed.
    Skipped when the option has clamps (the clamps hold the part)."""
    if part is None or fx.get("clamps"):
        return []
    return [m + (" " + tag if tag else "") for m in _cog(part, fx)]


def _cog(part, fx):
    sup = []
    for L in fx.get("locators", []):
        d = L["dir"]
        n = math.sqrt(sum(x * x for x in d)) or 1
        if d[2] / n > 0.7:
            sup.append((round(L["at"][0], 3), round(L["at"][1], 3)))
    c = part.Center()
    h = _hull(sup)
    if len(h) < 3:
        return ["WARN   trọng tâm (%.1f, %.1f): chưa đủ 3 điểm đỡ hướng +Z để kiểm tra" % (c.x, c.y)]
    m = min(((b[0] - a[0]) * (c.y - a[1]) - (b[1] - a[1]) * (c.x - a[0])) / math.hypot(b[0] - a[0], b[1] - a[1])
            for a, b in zip(h, h[1:] + h[:1]))
    if m >= 0:
        return ["OK     trọng tâm (%.1f, %.1f) trong vùng đỡ, cách mép %.1f mm" % (c.x, c.y, m)]
    return ["ERROR  trọng tâm (%.1f, %.1f) NGOÀI vùng đỡ %.1f mm – chi tiết sẽ lật: dời/thêm điểm đỡ "
            "hoặc thêm kẹp" % (c.x, c.y, -m)]


def bom(insts):
    """Group instances into BOM lines: make first, then buy."""
    lines = {}
    order = []
    for it in insts:
        s = it["spec"]
        key = (s.get("type", "make"), s.get("name", it["id"]), s.get("std", ""), s.get("material", ""))
        if key not in lines:
            lines[key] = {"type": key[0], "name": key[1], "std": key[2], "material": key[3], "qty": 0,
                          "ids": [], "note": s.get("note", "")}
            order.append(key)
        lines[key]["qty"] += 1
        if it["id"] not in lines[key]["ids"]:
            lines[key]["ids"].append(it["id"])
    out = [lines[k] for k in order if k[0] == "make"] + [lines[k] for k in order if k[0] != "make"]
    for i, l in enumerate(out):
        l["pos"] = i + 1
    return out


def load_part(path):
    if not path:
        return None
    sh = cq.importers.importStep(path)
    sols = sh.solids().vals()
    return sols[0] if len(sols) == 1 else cq.Compound.makeCompound(sols)
