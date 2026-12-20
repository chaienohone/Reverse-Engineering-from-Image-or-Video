"""fixture.py – assembly-fixture pipeline (clamp-free by default, optional toggle clamps).

  python fixture.py analyze  part.step     out/   # compact datum report + part_views.png
  python fixture.py concepts concepts.json out/   # 2 options -> concepts.pdf (one 2D sheet each)
  python fixture.py build    fixture.json  out/   # chosen option -> STEP files + assembly drawing PDF
Printed output is kept short on purpose (token budget): only problems + a summary line.
"""
import sys, os, json, argparse, datetime
import numpy as np
import cadquery as cq
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fixlib as F
import draw as D
from matplotlib.backends.backend_pdf import PdfPages
for _s in (sys.stdout, sys.stderr):  # bảng mã console Windows (cp1252) không in được tiếng Việt
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


# ====================================================================== analyze
def analyze(step, out):
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    part = F.load_part(step)
    bb = part.BoundingBox()
    r = lambda v, n=1: round(float(v), n)
    lines = ["PART %s  bbox x[%g,%g] y[%g,%g] z[%g,%g]  size %gx%gx%g  mass thep %gg / nhua %gg" % (
        os.path.basename(step), r(bb.xmin), r(bb.xmax), r(bb.ymin), r(bb.ymax), r(bb.zmin), r(bb.zmax),
        r(bb.xlen), r(bb.ylen), r(bb.zlen), r(part.Volume() * 7.85e-3), r(part.Volume() * 1.2e-3))]
    tot = sum(f.Area() for f in part.Faces())
    planes, holes, seen = [], [], set()
    for f in part.Faces():
        b = f.BoundingBox()
        if f.geomType() == "PLANE" and f.Area() > 0.02 * tot:
            n = f.normalAt()
            planes.append((f.Area(), "PLANE A=%d n=(%g,%g,%g) x[%g,%g] y[%g,%g] z[%g,%g]" % (
                f.Area(), r(n.x), r(n.y), r(n.z), r(b.xmin), r(b.xmax), r(b.ymin), r(b.ymax), r(b.zmin), r(b.zmax))))
        elif f.geomType() == "CYLINDER":
            cy = BRepAdaptor_Surface(f.wrapped).Cylinder()
            A, Dd = cy.Location(), cy.Axis().Direction()
            a = np.array([A.X(), A.Y(), A.Z()]); d = np.array([Dd.X(), Dd.Y(), Dd.Z()])
            dia = 2 * cy.Radius()
            span = abs(np.array([b.xlen, b.ylen, b.zlen]) @ np.abs(d))
            full = f.Area() / (np.pi * dia * max(span, 1e-6))   # 1.0 = full 360° surface
            vs, ts = f.tessellate(0.1)
            q = np.mean([[vs[i].x, vs[i].y, vs[i].z] for i in ts[0]], axis=0) if ts else a
            nn = f.normalAt(cq.Vector(*q)); nn = np.array([nn.x, nn.y, nn.z])
            rad = (q - a) - d * ((q - a) @ d)
            kind = "HOLE" if nn @ rad < 0 else "BOSS"
            if full < 0.45 and dia < 0.3 * max(bb.xlen, bb.ylen):
                continue                                    # fillet / bend radius – skip
            c = a - d * (a @ d) + d * (np.array([(b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2]) @ d)
            key = (kind, round(dia, 1), tuple(np.round(c, 0)))
            if key in seen:
                continue
            seen.add(key)
            holes.append("%s d=%g axis=(%g,%g,%g) at=(%g,%g,%g) len=%g%s" % (
                kind, r(dia, 2), r(d[0]), r(d[1]), r(d[2]), r(c[0]), r(c[1]), r(c[2]), r(span),
                "" if full > 0.9 else " ARC%d%%" % (full * 100)))
    planes.sort(key=lambda t: -t[0])
    lines += [p for _, p in planes[:8]] + holes
    os.makedirs(out, exist_ok=True)
    sh = D.Sheet(True)
    for v, bx in {"iso": (30, 110, 120, 85), "front": (160, 110, 125, 85), "top": (30, 12, 120, 90),
                  "left": (160, 12, 125, 90)}.items():
        D.render_shaded(sh, [(part, "#8fa8c8", 1.0)], v, bx, edges_shape=part)
        sh.text(bx[0], bx[1] + bx[3] + 1, {"iso": "ISO (+X -Y +Z)", "front": "from -Y", "top": "from +Z",
                                            "left": "from -X"}[v], 2.5)
    sh.png(os.path.join(out, "part_views.png"), dpi=90)
    print("\n".join(lines))
    print("-> " + os.path.join(out, "part_views.png"))


# ====================================================================== views
def view_block(sheet, insts, part, area, show_part=True, gap=12, iso=False, symbols=None, iso_w=80, mL=14):
    """front / top / left (first-angle) of the fixture; product filled orange.
    The scale is the largest that fits `area` (may be non-standard, e.g. 1:1,5) and the
    view group is centred in `area` so it fills the sheet instead of hugging a corner."""
    comp = cq.Compound.makeCompound([it["solid"] for it in insts])
    names = ["front", "top", "left"]
    vis = {v: D.hlr(comp, v)[0] for v in names}
    pv = {v: (D.hlr(part, v)[0] if (part is not None and show_part) else []) for v in names}
    ex = {v: D.extent(vis[v] + pv[v]) for v in names}
    u0 = min(ex["front"][0], ex["top"][0]); u1 = max(ex["front"][2], ex["top"][2])
    z0 = min(ex["front"][1], ex["left"][1]); z1 = max(ex["front"][3], ex["left"][3])
    Wx, Hz = u1 - u0, z1 - z0
    Hy = ex["top"][3] - ex["top"][1]; Wl = ex["left"][2] - ex["left"][0]
    x0, y0, x1, y1 = area
    # room kept around the group: left = overall dims, top = view name, bottom = width dim,
    # right = locator symbols / labels sticking out of the views
    mR, mT, mB = 8, 6, 11
    iso_room = (iso_w + gap) if iso else 0
    availW = x1 - x0 - mL - mR - gap - iso_room
    availH = y1 - y0 - mT - mB - gap
    k, sc = D.fit_scale([(Wx + Wl, availW), (Hz + Hy, availH)])
    BW = (Wx + Wl) * k + gap + iso_room
    BH = (Hz + Hy) * k + gap
    fx = x0 + mL + max(0, (x1 - x0 - mL - mR - BW) / 2)
    top = y1 - mT - max(0, (y1 - y0 - mT - mB - BH) / 2)
    fy = top - Hz * k
    V = {"front": D.View(sheet, "front", (u0, z0), (fx, fy), k),
         "top": D.View(sheet, "top", (u0, ex["top"][1]), (fx, fy - gap - Hy * k), k),
         "left": D.View(sheet, "left", (ex["left"][0], z0), (fx + Wx * k + gap, fy), k)}
    tri = D.tri_cache(part) if (part is not None and show_part) else None
    for v in names:
        if tri is not None:
            D.fill_part(sheet, V[v], tri)
            V[v].lines(pv[v], lw=D.LW_THIN * 1.3, color=D.PART_EDGE, z=2.5)
        V[v].lines(vis[v], lw=D.LW_THICK)
    def box_of(v):
        e = D.extent(vis[v]); return V[v].map(e[:2]), V[v].map(e[2:])
    a, b = box_of("front")
    D.dim_linear(sheet, a, (a[0], b[1]), -6, "%.0f" % ((b[1] - a[1]) / k), horizontal=False)
    a, b = box_of("top")
    D.dim_linear(sheet, a, (b[0], a[1]), -6, "%.0f" % ((b[0] - a[0]) / k))
    D.dim_linear(sheet, a, (a[0], b[1]), -6, "%.0f" % ((b[1] - a[1]) / k), horizontal=False)
    for v in names:
        e = D.extent(vis[v] + pv[v]); a, b = V[v].map(e[:2]), V[v].map(e[2:])
        sheet.text((a[0] + b[0]) / 2, b[1] + 2.0, D.VIEW_NAMES[v], 2.2, ha="center", color="#444444")
    if symbols:
        for v in names:
            for L in symbols.get("locators", []):
                D.locator_symbol(sheet, V[v], L["at"], L["dir"], L["label"])
            for L in symbols.get("clamps", []):
                D.clamp_symbol(sheet, V[v], L["at"], L["dir"], L["label"])
    if iso:
        ix0 = fx + (Wx + Wl) * k + 2 * gap
        box = (ix0, y0 + 2, x1 - mR - ix0, y1 - y0 - 4)
        if box[2] > 25 and box[3] > 25:
            D.render_shaded(sheet, [(it["solid"], F.color_of(it), 1.0) for it in insts], "iso", box,
                            edges_shape=comp)
    return V, sc


def legend(sh, x, y, show_part, clamps=False):
    D.locator_symbol(sh, D.View(sh, "front", (0, 0), (x + 2, y + 2.6), 1), (0, 0, 0), (0, 0, 1), "")
    sh.text(x + 5, y, "điểm định vị", 2.0)
    if show_part:
        sh.rect(x + 32, y - 0.5, 8, 3, fill=True, fc=D.PART_FILL, ec=D.PART_EDGE)
        sh.text(x + 42, y, "sản phẩm (tham chiếu, không thuộc đồ gá)", 2.0)
    if clamps:
        sh.text(x + 105, y, "K = điểm kẹp (mũi tên đỏ = hướng lực kẹp)", 2.0, color="#c0392b")


def _rel(spec_path, p):
    """Paths in a spec JSON are relative to that JSON file (absolute paths unchanged)."""
    if not p or os.path.isabs(p):
        return p
    return os.path.join(os.path.dirname(os.path.abspath(spec_path)), p)


def _run_checks(insts, part, fx, tag, base=None):
    msgs = F.check(insts, part, fx, base)
    bad = [m for m in msgs if not m.startswith("OK")]
    print("%s: %d chi tiết, %d kiểm tra OK, %d lỗi/cảnh báo" % (tag, len(insts), len(msgs) - len(bad), len(bad)))
    for m in msgs:                     # trọng tâm luôn in (nền và cụm), lỗi/cảnh báo luôn in
        if m in bad or "trọng tâm" in m:
            print("  " + m)
    return bad


# ====================================================================== concepts
def cmd_concepts(spec_path, out, show_part):
    spec = json.load(open(spec_path, encoding="utf-8"))
    date = spec.get("date", datetime.date.today().strftime("%d/%m/%Y"))
    os.makedirs(out, exist_ok=True)
    part = F.load_part(_rel(spec_path, spec.get("part")))
    base = F.load_part(_rel(spec_path, spec.get("base")))
    pdfp = os.path.join(out, "concepts.pdf")
    n = len(spec["options"])
    with PdfPages(pdfp) as pdf:
        for i, o in enumerate(spec["options"]):
            insts = F.build(o)
            _run_checks(insts, part, o, "PA " + o["id"], base)
            sh = D.Sheet(True)
            X0 = sh.fx0 + 3
            sh.text(X0, sh.fy1 - 8, "PHƯƠNG ÁN %s – %s" % (o["id"], o["name"].upper()), 4.2, weight="bold")
            sh.text(X0, sh.fy1 - 13.5, spec.get("project", ""), 2.5, color="#444444")
            hdr = sh.fy1 - 16
            sh.line([(sh.fx0, hdr), (sh.fx1, hdr)])
            bottom = sh.fy0 + 35                       # top of the title block + 3 mm
            if o.get("scheme"):
                tb_top = sh.fy0 + 8 + (len(o["scheme"]) + 1) * 4.0
                sh.text(X0, tb_top + 1.5, "Sơ đồ định vị 3-2-1 " + ("(có kẹp: %s)" % ", ".join(c["label"] for c in o["clamps"])
                        if o.get("clamps") else "(không kẹp, giữ bằng trọng lực)"), 2.4,
                        weight="bold", color="#0b3d75")
                D.table(sh, X0, tb_top, [("Phần tử định vị", 66, "l"), ("Điểm", 14, "c"), ("Khống chế", 40, "l")],
                        [[s["elem"], s["pts"], s["dof"]] for s in o["scheme"]], h=1.9, row_h=4.0)
                bottom = max(bottom, tb_top + 6)
            V, sc = view_block(sh, insts, part, (sh.fx0, bottom, sh.fx1, hdr), show_part, gap=11, symbols=o)
            legend(sh, X0, sh.fy0 + 2.5, show_part, bool(o.get("clamps")))
            sh.title_block("Đồ gá lắp ráp – PA %s" % o["id"], material="—", scale=sc, sheet="%d/%d" % (i + 1, n),
                           subtitle=spec.get("drawing_no", "Concept 2D"), drawn=spec.get("designer", ""), date=date)
            if spec.get("preliminary"):
                D.stamp_preliminary(sh)
            sh.png(os.path.join(out, "concept_%s.png" % o["id"]), dpi=80)
            sh.save(pdf)
    print("-> " + pdfp)


# ====================================================================== measurement gate
def measurement_gate(spec, spec_path):
    """Detailed fixture only on measured locating geometry. Returns error lines (empty = OK)."""
    errs = []
    for key in ("assembly", "requires_meas"):
        if key not in spec:
            errs.append('ERROR fixture.json thiếu "%s"' % key)
    if errs:
        return errs, 0
    if not spec["requires_meas"]:
        return ['ERROR "requires_meas" rỗng – liệt kê các feature đồ gá tì/định vị vào'], 0
    here = os.path.dirname(os.path.abspath(__file__))
    for sub in ("part", "assembly"):
        p = os.path.join(os.path.dirname(here), sub)
        if p not in sys.path:
            sys.path.insert(0, p)
    import assembly as A
    from spec_check import unmeasured
    ap = _rel(spec_path, spec["assembly"])
    try:
        asm = A.load(ap)
    except A.AssemblyError as e:
        return ["ERROR %s" % e], 0
    n_missing = 0
    for ref in spec["requires_meas"]:
        pid, _, fid = ref.partition(".")
        if pid not in asm["_specs"]:
            errs.append("ERROR không tìm thấy %s – chi tiết hợp lệ: %s" % (ref, ", ".join(asm["_specs"])))
            continue
        try:
            miss = unmeasured(asm["_specs"][pid], [fid])
        except KeyError as e:
            errs.append("ERROR không tìm thấy %s – %s" % (ref, e.args[0]))
            continue
        if miss:
            errs.append("ERROR %s chưa đo: %s" % (ref, ", ".join(miss[fid])))
            n_missing += len(miss[fid])
    # the STEP the checks run on must be rebuilt after the last spec/assembly change
    srcs = [ap] + [os.path.join(asm["_dir"], p["spec"]) for p in asm["parts"]]
    newest = max(srcs, key=os.path.getmtime)
    for key in ("part", "base"):
        sp = _rel(spec_path, spec.get(key))
        if sp and os.path.exists(sp) and os.path.getmtime(sp) < os.path.getmtime(newest):
            errs.append("ERROR STEP %s (%s) cũ hơn %s – chạy lại tools/assembly/assembly.py trước"
                        % (key, os.path.basename(sp), os.path.basename(newest)))
    return errs, n_missing


# ====================================================================== build (final)
def _anchor(it, others, view):
    n, _, _ = D.basis(view)
    cands = []
    for f in it["solid"].Faces():
        try:
            vs, ts = f.tessellate(0.2)
        except Exception:
            continue
        if not ts:
            continue
        P = np.array([[v.x, v.y, v.z] for v in vs]); tri = P[np.array(ts)]
        ar = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        c = tri[int(np.argmax(ar))].mean(axis=0)
        fn = f.normalAt(cq.Vector(*c)); dp = np.array([fn.x, fn.y, fn.z]) @ n
        if dp > 0.3:
            cands.append((ar.sum() * dp, c))
    cands.sort(key=lambda t: -t[0])
    for _, c in cands[:4]:
        seg = cq.Edge.makeLine(cq.Vector(*(c + n * 0.05)), cq.Vector(*(c + n * 3000)))
        if all((not F._bb_overlap(seg, o["solid"])) or seg.distance(o["solid"]) > 1e-3 for o in others):
            return c
    return None


def place_balloons(sheet, V, insts, bl, order=("top", "front", "left")):
    pos_of = {i: l["pos"] for l in bl for i in l["ids"]}
    comp = cq.Compound.makeCompound([i["solid"] for i in insts])
    done, per_view = set(), {v: [] for v in order}
    for it in insts:
        p = pos_of[it["id"]]
        if p in done:
            continue
        others = [o for o in insts if o is not it]
        for v in order:
            c = _anchor(it, others, v)
            if c is not None:
                per_view[v].append((p, V[v].p(c))); done.add(p); break
        if p not in done:                       # hidden everywhere (e.g. screws from below)
            cc = it["solid"].Center()
            per_view["front"].append((p, V["front"].p((cc.x, cc.y, cc.z)))); done.add(p)
    for v, lst in per_view.items():
        if not lst:
            continue
        e = D.extent(D.hlr(comp, v)[0])
        a, b = V[v].map(e[:2]), V[v].map(e[2:])
        cx = (a[0] + b[0]) / 2
        for side in ("L", "R"):
            items = sorted([t for t in lst if (t[1][0] < cx) == (side == "L")], key=lambda t: -t[1][1])
            if not items:
                continue
            x = a[0] - 15 if side == "L" else b[0] + 9   # left side clears the overall dims
            ys = []
            for _, an in items:
                ys.append(min(an[1], ys[-1] - 7.2) if ys else an[1])
            sh_ = np.mean([an[1] for _, an in items]) - np.mean(ys)
            for (p, an), yy in zip(items, ys):
                D.balloon(sheet, an, (x, yy + sh_), p)


def cmd_build(spec_path, out, show_part):
    spec = json.load(open(spec_path, encoding="utf-8"))
    errs, n_missing = measurement_gate(spec, spec_path)
    if errs:
        for e in errs:
            print(e)
        if n_missing:
            print("Cần đo thêm %d kích thước trước khi dựng đồ gá chi tiết." % n_missing)
        sys.exit(2)
    date = spec.get("date", datetime.date.today().strftime("%d/%m/%Y"))
    fx = spec["fixture"]
    os.makedirs(out, exist_ok=True)
    part = F.load_part(_rel(spec_path, spec.get("part")))
    insts = F.build(fx)
    bad = _run_checks(insts, part, fx, "Đồ gá", F.load_part(_rel(spec_path, spec.get("base"))))
    if any(m.startswith("ERROR") for m in bad):
        print("Đồ gá còn lỗi – sửa mọi dòng ERROR, không xuất STEP.")
        sys.exit(3)
    bl = F.bom(insts)
    pos_of = {i: l["pos"] for l in bl for i in l["ids"]}
    name = spec.get("asm_name", "do_ga")
    sd = os.path.join(out, "step"); os.makedirs(sd, exist_ok=True)
    asm = cq.Assembly(name=name)
    import matplotlib.colors as mc
    for it in insts:
        nm = "%02d_%s%s" % (pos_of[it["id"]], it["id"], ("_%d" % it["inst"]) if it["n_inst"] > 1 else "")
        cq.exporters.export(it["solid"], os.path.join(sd, nm + ".step"))
        asm.add(it["solid"], name=nm, color=cq.Color(*mc.to_rgb(F.color_of(it))))
    ap = os.path.join(out, "%s_assembly.step" % name)
    (asm.export if hasattr(asm, "export") else asm.save)(ap, "STEP")
    with open(os.path.join(out, "bom.csv"), "w", encoding="utf-8-sig") as fh:
        fh.write("VT;Ten goi;SL;Vat lieu;Tieu chuan / ma;Loai;Ghi chu\n")
        for l in bl:
            fh.write("%d;%s;%d;%s;%s;%s;%s\n" % (l["pos"], l["name"], l["qty"], l["material"], l["std"],
                                                "Tự chế" if l["type"] == "make" else "Mua", l["note"]))
    pdfp = os.path.join(out, "%s_ban_ve_lap.pdf" % name)
    title = spec.get("title", "Đồ gá lắp ráp")
    with PdfPages(pdfp) as pdf:
        sh = D.Sheet(True)
        V, sc = view_block(sh, insts, part, (sh.fx0, sh.fy0 + 35, sh.fx1, sh.fy1), show_part, gap=15, iso=True, mL=26)
        place_balloons(sh, V, insts, bl)
        for dm in spec.get("dims", []):
            v = V[dm["view"]]
            a, b = v.p(dm["p1"]), v.p(dm["p2"])
            hz = dm.get("dir", "h") == "h"
            val = abs((b[0] - a[0]) if hz else (b[1] - a[1])) / v.k
            D.dim_linear(sh, a, b, dm.get("off", 8), dm.get("text", "%g" % round(val, 2)) + dm.get("tol", ""),
                         horizontal=hz)
        X0 = sh.fx0 + 3
        y = sh.fy0 + 31
        sh.text(X0, y, "Yêu cầu kỹ thuật:", 2.5, weight="bold"); y -= 3.8
        for i, n in enumerate(spec.get("notes", [])):
            y = D.paragraph(sh, X0, y, sh.fx1 - 143 - X0, "%d. %s" % (i + 1, n), 2.1)
        legend(sh, X0, sh.fy0 + 2.5, show_part)
        sh.title_block(title, material="—", scale=sc, sheet="1/2", subtitle=spec.get("drawing_no", "BẢN VẼ LẮP"),
                       drawn=spec.get("designer", ""), date=date)
        sh.png(os.path.join(out, "ban_ve_lap.png"), dpi=80)
        sh.save(pdf)
        sh = D.Sheet(True)
        sh.text(sh.fx0 + 3, sh.fy1 - 8, "BẢNG KÊ CHI TIẾT (BOM)", 4.2, weight="bold")
        cols = [("VT", 10, "c"), ("Tên gọi", 70, "l"), ("SL", 10, "c"), ("Vật liệu / nhiệt luyện", 50, "l"),
                ("Tiêu chuẩn / mã đặt hàng", 72, "l"), ("Loại", 18, "c"), ("Ghi chú", 34, "l")]
        D.table(sh, sh.fx0 + 3, sh.fy1 - 14, cols, [[l["pos"], l["name"], l["qty"], l["material"], l["std"],
                                     "Tự chế" if l["type"] == "make" else "Mua", l["note"]] for l in bl],
                h=2.3, row_h=6.0)
        sh.title_block(title, material="—", scale="—", sheet="2/2", subtitle="BẢNG KÊ",
                       drawn=spec.get("designer", ""), date=date)
        sh.save(pdf)
    import zipfile
    zp = os.path.join(out, "%s_step_tung_chi_tiet.zip" % name)
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for fn in sorted(os.listdir(sd)):
            z.write(os.path.join(sd, fn), fn)
    print("FINAL OUTPUT (send exactly these 2, the PDF is internal):\n  %s\n  %s" % (ap, zp))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["analyze", "concepts", "build"])
    ap.add_argument("src"); ap.add_argument("out")
    ap.add_argument("--no-part", action="store_true", help="không vẽ sản phẩm tham chiếu")
    a = ap.parse_args()
    {"analyze": lambda: analyze(a.src, a.out),
     "concepts": lambda: cmd_concepts(a.src, a.out, not a.no_part),
     "build": lambda: cmd_build(a.src, a.out, not a.no_part)}[a.cmd]()
