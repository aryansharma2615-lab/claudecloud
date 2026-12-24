"""Two fake machines (PC, Mac) sharing one Claude folder, and a local bare git repo."""
import hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
import pytest
TOOLS = Path(__file__).parent / "tools"


class Env:
    def __init__(s, t):
        s.t, s.root = t, t / "Claude"
        shutil.copytree(TOOLS, s.root / "tools", ignore=shutil.ignore_patterns("__pycache__"))
        s.user = {m: t / m / ".claude" / "skills" for m in ("PC", "Mac")}
        for m in s.user:
            s.skill(s.user[m], "sp-assembly-viewer", f"old {m}"); s.skill(s.user[m], "sp-sales", "same")
        s.skill(s.user["Mac"], "mac-only", "x")
        bare, s.repo = t / "origin.git", t / "sp-skills"
        g = lambda *a, d=t: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
        g("init", "-q", "--bare", "-b", "main", str(bare)); g("clone", "-q", str(bare), str(s.repo))
        s.skill(s.repo / "skills", "sp-assembly-viewer", "repo version")
        for a in (["config", "user.email", "t@t"], ["config", "user.name", "t"], ["add", "-A"], ["commit", "-qm", "i"], ["push", "-q", "-u", "origin", "HEAD"]):
            g(*a, d=s.repo)
        s.bare = bare

    def skill(s, base, n, body):
        (base / n).mkdir(parents=True, exist_ok=True); (base / n / "SKILL.md").write_text(body)

    def run(s, m, tool, *a, **env):
        e = {**os.environ, "SP_MACHINE": m, "SP_USER_SKILLS": str(s.user[m]), "SP_SKILLS_REPO": str(s.repo), **env}
        r = subprocess.run([sys.executable, str(s.root / "tools" / tool), *a], env=e, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def gate(s, feats, fail=None, stale=False):
        f = s.root / "AV" / "AV_FEATURES.json"; f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps({"features": [{"id": i} for i in feats]}))
        res = {v: {i: "fail" if (v, i) == fail else "pass" for i in feats} for v in ("desktop", "390")}
        g = s.root / "AV" / "res.json"
        g.write_text(json.dumps({"features_sha256": "x" if stale else hashlib.sha256(f.read_bytes()).hexdigest(), "results": res}))
        return str(g)

    def edit(s, body): (s.root / "skills-live/sp-assembly-viewer/SKILL.md").write_text(body)
    def rel(s, g): return s.run("PC", "skill_release.py", "sp-assembly-viewer", "--note", "n", "--gate", g)


@pytest.fixture
def e(tmp_path): return Env(tmp_path)


def test_pc_links_and_mac_fixes_itself(e):
    rc, o = e.run("PC", "skill_sync.py", "--init"); assert rc == 0, o
    live = e.root / "skills-live"
    assert os.path.samefile(e.user["PC"], live)
    assert [p for p in e.user["PC"].parent.glob("skills-backup-*/sp-sales/SKILL.md")]
    e.edit("v8"); rc, o = e.rel(e.gate(["screws"])); assert rc == 0, o
    row = (e.root / "SKILL_VERSIONS.md").read_text().splitlines()[-1]
    assert "| done " in row and "| pending |" in row and "optional" in row
    rc, o = e.run("Mac", "skill_sync.py", "--hook"); assert rc == 0
    assert os.path.samefile(e.user["Mac"], live) and (e.user["Mac"] / "sp-assembly-viewer/SKILL.md").read_text() == "v8"
    assert (live / "mac-only/SKILL.md").exists()
    assert "pending" not in (e.root / "SKILL_VERSIONS.md").read_text()
    assert [p for p in e.user["Mac"].parent.glob("skills-backup-*/sp-assembly-viewer/SKILL.md")][0].read_text() == "old Mac"


def test_half_synced_folder_changes_nothing(e):
    e.run("PC", "skill_sync.py", "--init"); e.edit("partial")
    rc, o = e.run("Mac", "skill_sync.py", "--hook")
    assert rc == 0 and "not fully synced" in o and not e.user["Mac"].is_symlink()
    assert (e.user["Mac"] / "sp-assembly-viewer/SKILL.md").read_text() == "old Mac"


def test_copy_fallback(e):
    e.run("PC", "skill_sync.py", "--init")
    rc, o = e.run("Mac", "skill_sync.py", "--hook", SP_FORCE_COPY="1")
    assert "using copies" in o and (e.user["Mac"] / "sp-assembly-viewer/SKILL.md").read_text() == "old PC"
    assert [p for p in e.user["Mac"].parent.glob("skills-backup-*/sp-assembly-viewer/SKILL.md")]


def test_conflict_flagged_and_blocks_release(e):
    e.run("PC", "skill_sync.py", "--init")
    (e.root / "skills-live/sp-assembly-viewer/SKILL.sync-conflict-1.md").write_text("c")
    assert "sync conflict" in e.run("PC", "skill_sync.py", "--hook")[1]
    e.edit("v8"); rc, o = e.rel(e.gate(["a"])); assert rc == 1 and "sync-conflict" in o


def test_release_gates(e):
    e.run("PC", "skill_sync.py", "--init"); e.edit("v8")
    for args, why in [((["a", "b"], ("390", "b")), "390"), ((["a"], None, True), "different")]:
        rc, o = e.rel(e.gate(*args)); assert rc == 1 and why in o, o
    assert not (e.root / "SKILL_VERSIONS.md").exists()
    # gate() rewrites the feature file, so each call is checked against its own current list
    assert e.rel(e.gate(["a", "b"]))[0] == 0
    assert "already released" in e.rel(e.gate(["a", "b"]))[1]
    e.edit("v8.1")
    assert "removed" in e.rel(e.gate(["a", "c"]))[1]
    assert "no new feature" in e.rel(e.gate(["a", "b"]))[1]
    rc, o = e.rel(e.gate(["a", "b", "c"])); assert rc == 0, o
    ar = e.root / "skill-releases/archive/sp-assembly-viewer"
    assert (ar / "before-first-release/SKILL.md").read_text() == "repo version" and (ar / "1.0.0/SKILL.md").read_text() == "v8"


def test_failed_push_leaves_nothing_half_released(e):
    e.run("PC", "skill_sync.py", "--init"); e.edit("v8"); g = e.gate(["a"])
    h = e.bare / "hooks/pre-receive"; h.write_text("#!/bin/sh\nexit 1\n"); h.chmod(0o755)
    rc, o = e.rel(g); assert rc == 1 and "push failed" in o
    assert not (e.root / "skills-live/sp-assembly-viewer/VERSION").exists() and not (e.root / "SKILL_VERSIONS.md").exists()
    h.unlink(); rc, o = e.rel(g); assert rc == 0, o
