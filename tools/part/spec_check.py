"""spec_check – id của feature và trạng thái đo (đo thật / ước lượng) trong spec chi tiết.

Quy ước: mỗi feature có "id" duy nhất; "meas": [tham số đã đo]. Tham số không nằm trong
"meas" là ước lượng từ ảnh. Tham chiếu bản sao mảng/đối xứng: "<id>#k" (k từ 1).
"""
import cadquery as cq

from partlib import AXES, _placements

NON_PARAM = {"op", "shape", "axis", "xdir", "color", "id", "meas", "name", "mirror", "array", "sel"}


def _numeric(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, (int, float)):
        return True
    return isinstance(v, list) and len(v) > 0 and all(_numeric(x) for x in v)


def feature_params(f: dict) -> list:
    ps = [k for k, v in f.items() if k not in NON_PARAM and _numeric(v)]
    if "array" in f:
        ps.append("array")
    return ps


def check_spec(spec: dict) -> list:
    errs, seen = [], set()
    for i, f in enumerate(spec.get("features", [])):
        fid = f.get("id")
        if not fid:
            errs.append(f"ERROR feature #{i} thiếu id")
            continue
        if fid in seen:
            errs.append(f"ERROR id trùng: {fid}")
        seen.add(fid)
        params = feature_params(f)
        for p in f.get("meas", []):
            if p not in params:
                errs.append(f"ERROR meas của {fid} có tham số không tồn tại: {p}")
    return errs


def _by_id(spec):
    return {f["id"]: f for f in spec.get("features", []) if f.get("id")}


def _get(spec, fid):
    fs = _by_id(spec)
    if fid not in fs:
        raise KeyError(f"không có feature '{fid}' trong {spec.get('name', '?')}; "
                       f"id hợp lệ: {', '.join(fs)}")
    return fs[fid]


def unmeasured(spec: dict, ids=None) -> dict:
    """{feature_id: [unmeasured params]}. A feature without an id is never measured (key "#i")."""
    out = {}
    if ids is not None:
        targets = [(i, _get(spec, i)) for i in ids]
    else:
        targets = [(f.get("id") or f"#{k}", f) for k, f in enumerate(spec.get("features", []))]
    for key, f in targets:
        meas = f.get("meas", []) if f.get("id") else []
        miss = [p for p in feature_params(f) if p not in meas]
        if miss:
            out[key] = miss
    return out


def feature_frame(spec: dict, ref: str):
    fid, _, k = ref.partition("#")
    f = _get(spec, fid)
    pls = _placements(f)
    k = int(k) if k else 1
    if not 1 <= k <= len(pls):
        raise KeyError(f"'{ref}': {fid} chỉ có {len(pls)} bản (#1..#{len(pls)})")
    p, ax, _, _ = pls[k - 1]
    axv = cq.Vector(*(AXES[ax] if isinstance(ax, str) else ax)).normalized()
    return cq.Vector(p.x, p.y, p.z), axv
