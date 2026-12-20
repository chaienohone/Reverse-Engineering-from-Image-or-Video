"""assembly.py – ghép các chi tiết (spec JSON) thành cụm lắp.

  python tools/assembly/assembly.py <assembly.json> <thư mục ra> [--compare ảnh@az,el ...]

Ghi: <name>_assembly.step (cây assembly), step/<id>[_k].step, <name>_base.step, <name>_iso.png,
<name>_compare.png (khi có --compare), <name>_ban_ve_lap.pdf/.png. In các dòng kiểm tra
(OK/WARN/ERROR) rồi dòng cuối "OK <n> chi tiết, SƠ BỘ|ĐÃ ĐO". Lỗi dữ liệu -> exit 2.
"""
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _sub in ("part", "fixture"):
    _p = str(HERE.parent / _sub)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import cadquery as cq  # noqa: E402
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec  # noqa: E402

from partlib import build as build_part  # noqa: E402
from spec_check import check_spec, feature_frame, unmeasured  # noqa: E402

AXIS_DIR = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}
COAX_TOL = 0.5


class AssemblyError(Exception):
    pass


def load(path) -> dict:
    path = Path(path)
    try:
        asm = json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        raise AssemblyError(f"không đọc được {path.name}: {e}")
    specs, ids = {}, set()
    for p in asm.get("parts", []):
        if p["id"] in ids:
            raise AssemblyError(f"id chi tiết trùng: {p['id']}")
        ids.add(p["id"])
        sp = (path.parent / p["spec"]).resolve()
        try:
            specs[p["id"]] = json.loads(sp.read_text(encoding="utf-8"))
        except Exception as e:
            raise AssemblyError(f"chi tiết {p['id']}: không đọc được spec {p['spec']}: {e}")
        errs = check_spec(specs[p["id"]])
        if errs:
            raise AssemblyError(f"chi tiết {p['id']} ({p['spec']}): " + "; ".join(errs))
    if asm.get("base") and asm["base"] not in ids:
        raise AssemblyError(f"base '{asm['base']}' không phải chi tiết nào; id hợp lệ: {', '.join(ids)}")
    asm["_specs"] = specs
    asm["_dir"] = str(path.parent)
    return asm


def _frame(asm, part_id, ref):
    """Local frame (point, axis) of '<feature>#k' on part `part_id`, as gp objects."""
    try:
        p, a = feature_frame(asm["_specs"][part_id], ref)
    except KeyError as e:
        raise AssemblyError(f"tham chiếu '{part_id}.{ref}' sai: {e.args[0]}")
    return gp_Pnt(p.x, p.y, p.z), gp_Dir(a.x, a.y, a.z)


def _split(asm, ref):
    pid, dot, rest = ref.partition(".")
    if not dot or pid not in asm["_specs"]:
        raise AssemblyError(f"tham chiếu '{ref}' sai: cần dạng <chi_tiet>.<feature>[#k]; "
                            f"chi tiết hợp lệ: {', '.join(asm['_specs'])}")
    return pid, rest


def _placement(asm, part_id, pl, placed):
    t = gp_Trsf()
    for ax, deg in pl.get("rot", []):
        r = gp_Trsf()
        r.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(*AXIS_DIR[ax.upper()])), deg * 3.141592653589793 / 180)
        t = r.Multiplied(t)
    move = [0.0, 0.0, 0.0]
    if "align" in pl:
        a_pt, _ = _frame(asm, part_id, pl["align"]["a"])
        bpid, bref = _split(asm, pl["align"]["b"])
        if bpid not in placed:
            raise AssemblyError(f"'{pl['align']['b']}': chi tiết {bpid} phải được đặt trước {part_id}")
        b_pt, _ = _frame(asm, bpid, bref)
        b_pt = b_pt.Transformed(placed[bpid])
        a_pt = a_pt.Transformed(t)
        move = [b_pt.X() - a_pt.X(), b_pt.Y() - a_pt.Y(), b_pt.Z() - a_pt.Z()]
        extra = pl.get("offset", [0, 0, 0])
    else:
        extra = pl.get("at", [0, 0, 0])
    move = [m + e for m, e in zip(move, extra)]
    tr = gp_Trsf()
    tr.SetTranslation(gp_Vec(*move))
    return tr.Multiplied(t)


def build_instances(asm: dict) -> list:
    import fixlib as F
    insts, placed = [], {}
    asm["_trsf"] = {}
    for p in asm["parts"]:
        spec = asm["_specs"][p["id"]]
        solid, warns, _ = build_part(spec, log=lambda *_: None)
        for w in warns:
            print(f"WARN {p['id']}: {w}")
        pls = p.get("place") or [{}]
        trs = [_placement(asm, p["id"], pl, placed) for pl in pls]
        placed[p["id"]] = trs[0]
        asm["_trsf"][p["id"]] = trs
        meta = {"name": spec.get("title", spec.get("name", p["id"])), "type": "make",
                "material": spec.get("material", "chưa rõ"), "color": p.get("color", "alu")}
        for k, tr in enumerate(trs):
            it = {"id": p["id"], "inst": k + 1, "n_inst": len(trs), "spec": meta,
                  "solid": solid.moved(cq.Location(tr)), "info": {}}
            it["color_hex"] = F.color_of(it)
            insts.append(it)
    return insts


def interference(insts, tol_mm3=0.5) -> list:
    out = []
    for i, a in enumerate(insts):
        for b in insts[i + 1:]:
            ba, bb = a["solid"].BoundingBox(), b["solid"].BoundingBox()
            if (ba.xmax <= bb.xmin or bb.xmax <= ba.xmin or ba.ymax <= bb.ymin or bb.ymax <= ba.ymin
                    or ba.zmax <= bb.zmin or bb.zmax <= ba.zmin):
                continue
            try:
                v = a["solid"].intersect(b["solid"]).Volume()
            except Exception:
                v = 0
            if v > tol_mm3:
                x, y = sorted([a, b], key=lambda t: insts.index(t), reverse=True)
                out.append(f"ERROR {x['id']}#{x['inst']} chồng lấn {y['id']}#{y['inst']} {v:.1f} mm3")
    return out


def coaxial_report(asm, insts) -> list:
    out = []
    for ra, rb in asm.get("check_coaxial", []):
        frames = []
        for ref in (ra, rb):
            pid, fref = _split(asm, ref)
            pt, d = _frame(asm, pid, fref)
            tr = asm["_trsf"][pid][0]
            frames.append((pt.Transformed(tr), d.Transformed(tr)))
        (pa, da), (pb, _) = frames
        v = gp_Vec(pa, pb)
        u = gp_Vec(da)
        dist = v.Subtracted(u.Multiplied(v.Dot(u))).Magnitude()
        if dist <= COAX_TOL:
            out.append(f"OK    {ra} – {rb} đồng trục (lệch {dist:.1f} mm)")
        else:
            out.append(f"WARN  {ra} – {rb} lệch {dist:.1f} mm – tỉ lệ ước lượng không khớp, "
                       f"sửa kích thước chi tiết")
    return out


def preliminary(asm) -> bool:
    return any(unmeasured(s) for s in asm["_specs"].values())


def _inst_name(it):
    return it["id"] if it["n_inst"] == 1 else f"{it['id']}_{it['inst']}"


def write_outputs(asm, insts, out: Path, compare=()):
    import matplotlib.colors as mc
    from render import render
    from build import compare_sheet
    from render import face_colors
    out = Path(out)
    (out / "step").mkdir(parents=True, exist_ok=True)
    name = asm.get("name", "cum")
    a = cq.Assembly(name=name)
    for it in insts:
        nm = _inst_name(it)
        cq.exporters.export(it["solid"], str(out / "step" / f"{nm}.step"))
        a.add(it["solid"], name=nm, color=cq.Color(*mc.to_rgb(it["color_hex"])))
    ap = out / f"{name}_assembly.step"
    (a.export if hasattr(a, "export") else a.save)(str(ap), "STEP")
    base = asm.get("base") or insts[0]["id"]
    bs = [it["solid"] for it in insts if it["id"] == base]
    cq.exporters.export(bs[0] if len(bs) == 1 else cq.Compound.makeCompound(bs), str(out / f"{name}_base.step"))
    comp = cq.Compound.makeCompound([it["solid"] for it in insts])
    cols = face_colors(comp, [(it["solid"], it["color_hex"]) for it in insts])
    render(comp, cols, -60, 28, 640).save(out / f"{name}_iso.png")
    if compare:
        compare_sheet(comp, cols, list(compare), str(out / f"{name}_compare.png"))
    return ap


def main(argv):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    compare = []
    if "--compare" in argv:
        i = argv.index("--compare")
        compare, argv = argv[i + 1:], argv[:i]
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        asm = load(argv[0])
        insts = build_instances(asm)
        msgs = interference(insts) + coaxial_report(asm, insts)
    except AssemblyError as e:
        print(f"ERROR {e}")
        return 2
    out = Path(argv[1])
    write_outputs(asm, insts, out, compare)
    from drawing import make_drawing
    make_drawing(asm, insts, out / f"{asm.get('name', 'cum')}_ban_ve_lap.pdf")
    for m in msgs:
        print(m)
    print(f"OK {len(insts)} chi tiết, {'SƠ BỘ' if preliminary(asm) else 'ĐÃ ĐO'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
