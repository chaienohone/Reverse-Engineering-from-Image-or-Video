import re

from conftest import ROOT

SKILLS = ["chuan-bi-anh", "dung-chi-tiet", "ghep-cum", "do-ga", "cap-nhat-so-do"]


def test_skills_frontmatter_and_paths():
    for name in SKILLS:
        text = (ROOT / ".claude" / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        assert m, name
        assert re.search(rf"^name: {name}$", m.group(1), re.M), name
        assert re.search(r"^description: .{40,}", m.group(1), re.M), name
        for path in re.findall(r"tools/[\w/]+\.(?:py|json)", text):
            assert (ROOT / path).exists(), f"{name}: {path}"


def test_claude_md_lists_every_skill():
    text = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    for name in SKILLS:
        assert name in text


def test_gitignore_excludes_data():
    assert "san-pham/" in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
