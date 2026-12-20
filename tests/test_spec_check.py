import copy
import json

import pytest

from conftest import run_tool


@pytest.fixture
def tam_de(data_dir):
    return json.load(open(data_dir / "tam_de.json", encoding="utf-8"))


def test_missing_and_duplicate_ids(tam_de):
    from spec_check import check_spec
    s = copy.deepcopy(tam_de)
    del s["features"][0]["id"]
    s["features"].append(dict(s["features"][1]))
    errs = check_spec(s)
    assert "ERROR feature #0 thiếu id" in errs
    assert "ERROR id trùng: lo_vit" in errs


def test_meas_unknown_param(tam_de):
    from spec_check import check_spec
    tam_de["features"][1]["meas"] = ["d", "khong_co"]
    assert "ERROR meas của lo_vit có tham số không tồn tại: khong_co" in check_spec(tam_de)


def test_unmeasured_default_all_estimated(tam_de):
    from spec_check import unmeasured
    u = unmeasured(tam_de)
    assert "d" in u["lo_vit"] and "at" in u["lo_vit"]
    assert "size" in u["than"]


def test_unmeasured_after_meas(tam_de):
    from spec_check import unmeasured
    tam_de["features"][1]["meas"] = ["d", "at", "depth"]
    assert "lo_vit" not in unmeasured(tam_de)


def test_unknown_id_lists_valid(tam_de):
    from spec_check import unmeasured
    with pytest.raises(KeyError) as e:
        unmeasured(tam_de, ["lo_vt"])
    assert "lo_vit" in str(e.value) and "than" in str(e.value)


def test_feature_frame_mirror_copies(tam_de):
    from spec_check import feature_frame
    pts = set()
    for k in range(1, 5):
        p, ax = feature_frame(tam_de, f"lo_vit#{k}")
        pts.add((round(p.x, 3), round(p.y, 3)))
        assert abs(abs(ax.z) - 1) < 1e-9
        assert abs(p.z - 10) < 1e-9
    assert pts == {(45, 25), (-45, 25), (45, -25), (-45, -25)}


def test_feature_frame_plain_id(tam_de):
    from spec_check import feature_frame
    p, _ = feature_frame(tam_de, "lo_vit")
    assert (p.x, p.y) == (45, 25)


def test_build_cli_prints_measured_count(tmp_path, data_dir):
    r = run_tool("part/build.py", data_dir / "tam_de.json", tmp_path)
    assert r.returncode == 0, r.stderr
    assert "ĐO: 0/2" in r.stdout


def test_cli_survives_non_utf8_console(tmp_path, data_dir):
    """Windows console/pipe encoding (cp1252) must not crash on Vietnamese output."""
    import os, subprocess, sys
    from conftest import TOOLS
    env = dict(os.environ, PYTHONIOENCODING="cp1252", MPLBACKEND="Agg")
    for script, args in (("part/build.py", [data_dir / "tam_de.json", tmp_path]),
                         ("prep/prep_images.py", [data_dir / "tam_de.json", tmp_path / "p"])):
        r = subprocess.run([sys.executable, str(TOOLS / script), *map(str, args)], capture_output=True, env=env)
        assert r.returncode == 0, r.stderr.decode("utf-8", "replace")
