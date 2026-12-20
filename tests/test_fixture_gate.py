import json
import shutil

import pytest

from conftest import run_tool
from test_fixture_assembly import _option


@pytest.fixture
def work(tmp_path, data_dir):
    for f in ("tam_de.json", "nap.json", "assembly.json"):
        shutil.copy(data_dir / f, tmp_path / f)
    r = run_tool("assembly/assembly.py", tmp_path / "assembly.json", tmp_path / "asm")
    assert r.returncode == 0, r.stderr
    return tmp_path


def _fixture_json(work, **over):
    o = _option("B", 10)
    spec = {"part": str(work / "asm" / "cum_mau_assembly.step"), "base": str(work / "asm" / "cum_mau_base.step"),
            "title": "Đồ gá thử", "asm_name": "DG_THU",
            "assembly": str(work / "assembly.json"), "requires_meas": ["than.lo_vit", "than.than"],
            "fixture": {"locators": o["locators"], "components": o["components"]}}
    spec.update(over)
    for k, v in over.items():
        if v is None:
            del spec[k]
    p = work / "fixture.json"
    p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return p


def _measure(path, ids):
    from spec_check import feature_params
    d = json.loads(path.read_text(encoding="utf-8"))
    for f in d["features"]:
        if f["id"] in ids:
            f["meas"] = feature_params(f)
    path.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")


def test_build_blocked_when_estimated(work):
    out = work / "out"
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work), out)
    assert r.returncode == 2
    assert "ERROR than.lo_vit chưa đo:" in r.stdout
    assert r.stdout.strip().splitlines()[-1] == "Cần đo thêm 3 kích thước trước khi dựng đồ gá chi tiết."
    assert not list(out.rglob("*.step")) if out.exists() else True


def test_build_ok_when_measured(work):
    _measure(work / "tam_de.json", {"lo_vit", "than"})
    assert run_tool("assembly/assembly.py", work / "assembly.json", work / "asm").returncode == 0
    out = work / "out"
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work), out)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (out / "DG_THU_assembly.step").exists()


def test_renamed_feature_blocks(work):
    _measure(work / "tam_de.json", {"lo_vit", "than"})
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work, requires_meas=["than.lo_cu"]), work / "out")
    assert r.returncode == 2
    assert "không tìm thấy than.lo_cu" in r.stdout and "lo_vit" in r.stdout


def test_unknown_part_blocks(work):
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work, requires_meas=["vo.lo_vit"]), work / "out")
    assert r.returncode == 2 and "không tìm thấy vo.lo_vit" in r.stdout


@pytest.mark.parametrize("key", ["requires_meas", "assembly"])
def test_missing_keys(work, key):
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work, **{key: None}), work / "out")
    assert r.returncode == 2
    assert f'ERROR fixture.json thiếu "{key}"' in r.stdout


def test_empty_requires_meas_blocks(work):
    r = run_tool("fixture/fixture.py", "build", _fixture_json(work, requires_meas=[]), work / "out")
    assert r.returncode == 2
