"""Build a part from a JSON spec -> STEP + 2D preview (SVG + PNG).

usage: python build.py part.json [out_dir]
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadquery as cq  # noqa: E402
from OCP.gp import gp_Ax2, gp_Pnt, gp_Dir  # noqa: E402
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape  # noqa: E402
from OCP.HLRAlgo import HLRAlgo_Projector  # noqa: E402
from OCP.BRepLib import BRepLib  # noqa: E402
from partlib import build  # noqa: E402
for _s in (sys.stdout, sys.stderr):  # bảng mã console Windows (cp1252) không in được tiếng Việt
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass
from spec_check import check_spec, unmeasured  # noqa: E402

# view name -> (normal towards viewer, screen-x direction)
VIEWS = {
    "FRONT (nhìn từ -Y)": ((0, -1, 0), (1, 0, 0)),
    "RIGHT (nhìn từ +X)": ((1, 0, 0), (0, 1, 0)),
    "TOP (nhìn từ +Z)": ((0, 0, 1), (1, 0, 0)),
    "ISO": ((1, -1, 1), (1, 1, 0)),
}


def project(shape, n, xd):
    hlr = HLRBRep_Algo()
    hlr.Add(shape.wrapped)
    hlr.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(), gp_Dir(*n), gp_Dir(*xd))))
    hlr.Update()
    hlr.Hide()
    h = HLRBRep_HLRToShape(hlr)
    out = {"vis": [], "hid": [], "smooth": []}
    for key, comps in (("vis", (h.VCompound(), h.OutLineVCompound())),
                       ("smooth", (h.Rg1LineVCompound(),)),
                       ("hid", (h.HCompound(), h.OutLineHCompound()))):
        for c in comps:
            if c.IsNull():
                continue
            BRepLib.BuildCurves3d_s(c, 1e-4)
            for e in cq.Shape.cast(c).Edges():
                k = 2 if e.geomType() == "LINE" else 72
                pts = [e.positionAt(i / (k - 1)) for i in range(k)]
                out[key].append([(p.x, p.y) for p in pts])
    return out


def _bbox(views):
    xs = [x for v in views for pl in v["vis"] + v["hid"] for x, _ in pl]
    ys = [y for v in views for pl in v["vis"] + v["hid"] for _, y in pl]
    return min(xs), max(xs), min(ys), max(ys)


def render_svg(part, spec, warnings, iso_png=None):
    W, H, CW, CH, PAD = 1400, 1060, 680, 470, 60
    cells = [(10, 10), (710, 10), (10, 490), (710, 490)]
    proj = {k: project(part, *v) for k, v in VIEWS.items() if not (k == "ISO" and iso_png)}
    names = list(VIEWS)
    if iso_png:  # shaded iso replaces the line iso
        import base64
        b64 = base64.b64encode(open(iso_png, "rb").read()).decode()
    # one common scale for the 3 orthographic views
    ortho = [proj[k] for k in names[:3]]
    s_o = min(min((CW - 2 * PAD) / max(b[1] - b[0], 1e-6), (CH - 2 * PAD) / max(b[3] - b[2], 1e-6))
              for b in map(lambda v: _bbox([v]), ortho))
    bb = part.BoundingBox()
    dims = {names[0]: (bb.xlen, bb.zlen), names[1]: (bb.ylen, bb.zlen), names[2]: (bb.xlen, bb.ylen)}
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
           f'font-family="DejaVu Sans" font-size="14">',
           f'<rect width="{W}" height="{H}" fill="white"/>']
    for name, (cx, cy) in zip(names, cells):
        if name == "ISO" and iso_png:
            svg.append(f'<rect x="{cx}" y="{cy}" width="{CW}" height="{CH}" fill="none" stroke="#bbb"/>')
            sz = CH - 10
            svg.append(f'<image x="{cx + (CW - sz) / 2}" y="{cy + 5}" width="{sz}" height="{sz}" '
                       f'href="data:image/png;base64,{b64}"/>')
            svg.append(f'<text x="{cx + 10}" y="{cy + 22}" font-weight="bold">ISO</text>')
            continue
        v = proj[name]
        x0, x1, y0, y1 = _bbox([v])
        s = s_o if name != "ISO" else min((CW - 2 * PAD) / (x1 - x0), (CH - 2 * PAD) / (y1 - y0))
        ox = cx + CW / 2 - s * (x0 + x1) / 2
        oy = cy + CH / 2 + s * (y0 + y1) / 2

        def tx(p):
            return f"{ox + s * p[0]:.1f},{oy - s * p[1]:.1f}"
        svg.append(f'<rect x="{cx}" y="{cy}" width="{CW}" height="{CH}" fill="none" stroke="#bbb"/>')
        svg.append(f'<text x="{cx + 10}" y="{cy + 22}" font-weight="bold">{name}</text>')
        for pl in v["hid"]:
            svg.append(f'<polyline points="{" ".join(map(tx, pl))}" fill="none" stroke="#999" '
                       f'stroke-width="0.8" stroke-dasharray="5,3"/>')
        for pl in v["smooth"]:  # tangent edges of fillets/rounds: thin
            svg.append(f'<polyline points="{" ".join(map(tx, pl))}" fill="none" stroke="#666" stroke-width="0.6"/>')
        for pl in v["vis"]:
            svg.append(f'<polyline points="{" ".join(map(tx, pl))}" fill="none" stroke="#000" stroke-width="1.4"/>')
        if name in dims:  # overall dimension lines
            a, b = dims[name]
            X0, X1, Y0, Y1 = ox + s * x0, ox + s * x1, oy - s * y1, oy - s * y0
            yb = Y1 + 25
            xr = X1 + 25
            svg.append(f'<path d="M{X0},{yb} H{X1} M{X0},{Y1 + 5} V{yb + 5} M{X1},{Y1 + 5} V{yb + 5}" stroke="#c00" fill="none"/>')
            svg.append(f'<text x="{(X0 + X1) / 2}" y="{yb + 18}" fill="#c00" text-anchor="middle">{a:.1f}</text>')
            svg.append(f'<path d="M{xr},{Y0} V{Y1} M{X1 + 5},{Y0} H{xr + 5} M{X1 + 5},{Y1} H{xr + 5}" stroke="#c00" fill="none"/>')
            svg.append(f'<text x="{xr + 8}" y="{(Y0 + Y1) / 2 + 5}" fill="#c00">{b:.1f}</text>')
    # title block
    holes = {}
    for f in spec["features"]:
        if f.get("shape") == "hole":
            arr = f.get("array", {})
            n = arr.get("circ") or (math.prod(arr["lin"]) if isinstance(arr.get("lin"), list) else arr.get("lin", 1))
            n *= 2 ** len(f.get("mirror", []))
            key = f"Ø{f['d']:g} " + ("thru" if f.get("depth", "thru") == "thru" else f"sâu {f['depth']:g}")
            holes[key] = holes.get(key, 0) + n
    lines = [f"{spec.get('name', 'part')}  |  Bao: {bb.xlen:.1f} × {bb.ylen:.1f} × {bb.zlen:.1f} mm (X×Y×Z)  |  "
             f"KÍCH THƯỚC ƯỚC LƯỢNG TỪ ẢNH – hiệu chỉnh bằng Smart Dimension",
             "Lỗ: " + ("; ".join(f"{n}×{k}" for k, n in holes.items()) or "—")]
    if warnings:
        lines.append("Cảnh báo: " + " | ".join(warnings)[:180])
    for i, t in enumerate(lines):
        svg.append(f'<text x="15" y="{985 + i * 22}">{t.replace("&", "&amp;").replace("<", "&lt;")}</text>')
    svg.append("</svg>")
    return "\n".join(svg)


def compare_sheet(part, cols, pairs, path, h=300):
    """pairs: list of 'photo.png@az,el' -> rows of [photo | render from same angle]."""
    from PIL import Image, ImageDraw
    from render import render
    rows = []
    for p in pairs:
        img_path, ang = p.rsplit("@", 1)
        az, el = map(float, ang.split(","))
        ph = Image.open(img_path).convert("RGB")
        ph = ph.resize((max(1, int(ph.width * h / ph.height)), h))
        rd = render(part, cols, az, el, h)
        row = Image.new("RGB", (ph.width + rd.width + 10, h), "white")
        row.paste(ph, (0, 0))
        row.paste(rd, (ph.width + 10, 0))
        ImageDraw.Draw(row).text((ph.width + 16, 4), f"az {az:g} el {el:g}", fill=(200, 0, 0))
        rows.append(row)
    cols_n = 2 if len(rows) > 2 else 1
    w = max(r.width for r in rows)
    n_r = math.ceil(len(rows) / cols_n)
    sheet = Image.new("RGB", (w * cols_n + 10 * (cols_n - 1), n_r * (h + 10)), (230, 230, 230))
    for i, r in enumerate(rows):
        sheet.paste(r, ((i % cols_n) * (w + 10), (i // cols_n) * (h + 10)))
    sheet.save(path)


def main():
    args = sys.argv[1:]
    pairs = []
    if "--compare" in args:
        i = args.index("--compare")
        pairs, args = args[i + 1:], args[:i]
    spec_path = args[0]
    out = args[1] if len(args) > 1 else os.path.dirname(os.path.abspath(spec_path))
    os.makedirs(out, exist_ok=True)
    spec = json.load(open(spec_path, encoding="utf-8"))
    name = spec.get("name", "part")
    spec_errs = check_spec(spec)
    part, warnings, colored = build(spec)
    warnings = spec_errs + warnings
    step = os.path.join(out, f"{name}.step")
    cq.exporters.export(part, step, cq.exporters.ExportTypes.STEP)
    from render import render, face_colors
    cols = face_colors(part, colored)
    iso_png = os.path.join(out, f"{name}_iso.png")
    render(part, cols, -60, 28, 640).save(iso_png)
    svg = render_svg(part, spec, warnings, iso_png)
    svg_path = os.path.join(out, f"{name}_preview.svg")
    open(svg_path, "w", encoding="utf-8").write(svg)
    png_path = os.path.join(out, f"{name}_preview.png")
    try:
        import cairosvg
        cairosvg.svg2png(bytestring=svg.encode(), write_to=png_path)
    except Exception as e:
        png_path = f"(PNG failed: {e})"
    bb = part.BoundingBox()
    print(f"OK  bbox X{bb.xlen:.1f} Y{bb.ylen:.1f} Z{bb.zlen:.1f}  vol {part.Volume():.0f} mm3  "
          f"faces {len(part.Faces())}  solids {len(part.Solids())}")
    print("STEP:", step)
    print("PNG :", png_path)
    if pairs:
        cmp_path = os.path.join(out, f"{name}_compare.png")
        compare_sheet(part, cols, pairs, cmp_path)
        print("CMP :", cmp_path)
    for w in warnings:
        print("WARN:", w)
    n_f = len(spec["features"])
    try:
        n_meas = n_f - len(unmeasured(spec))
    except KeyError:
        n_meas = 0
    print(f"ĐO: {n_meas}/{n_f}")


if __name__ == "__main__":
    main()
