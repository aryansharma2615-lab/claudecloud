"""Release one skill from skills-live: gate, archive, version, GitHub, .skill package, one row in SKILL_VERSIONS.md.

  python skill_release.py sp-assembly-viewer --note "v8 tabs" [--gate AV/verify_results.json]
  python skill_release.py --changed --note "..."      every skill that differs from the last release

sp-assembly-viewer is refused unless the verifier results are for the CURRENT AV_FEATURES.json, every feature passed
at desktop and 390, no released feature is missing, and at least one feature is new.
Verifier contract: {"features_sha256": sha256 of AV_FEATURES.json, "results": {"desktop": {id: "pass"}, "390": {...}}}
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import skill_sync as S

REPO = Path(os.environ.get("SP_SKILLS_REPO") or Path.home() / "sp-skills")     # keep the git clone OUTSIDE Syncthing
OUT = S.ROOT / "skill-releases"
FEATURES = S.ROOT / "AV" / "AV_FEATURES.json"
GATED = {"sp-assembly-viewer"}


class Refused(Exception):
    pass


def git(*a):
    r = subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise Refused(f"git {a[0]} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def ids(path):
    d = json.loads(path.read_text(encoding="utf-8"))
    return [f["id"] for f in (d["features"] if isinstance(d, dict) else d)]


def feature_gate(gate, skill):
    if not FEATURES.is_file():
        raise Refused("AV_FEATURES.json is missing")
    if not gate or not Path(gate).is_file():
        raise Refused("no verifier results given (--gate)")
    res, now = json.loads(Path(gate).read_text(encoding="utf-8")), ids(FEATURES)
    if len(now) != len(set(now)):
        raise Refused("duplicate ids in AV_FEATURES.json")
    if res.get("features_sha256") != hashlib.sha256(FEATURES.read_bytes()).hexdigest():
        raise Refused("verifier results are for a different AV_FEATURES.json; run the verifier again")
    for view in ("desktop", "390"):
        bad = [i for i in now if res.get("results", {}).get(view, {}).get(i) != "pass"]
        if bad:
            raise Refused(f"{len(bad)} feature(s) not passing at {view}: {', '.join(bad[:8])}")
    old = OUT / "archive" / skill / "AV_FEATURES.released.json"
    if old.is_file():
        before = set(ids(old))
        if before - set(now):
            raise Refused(f"features removed since the last release: {', '.join(sorted(before - set(now)))}")
        if not set(now) - before:
            raise Refused("no new feature added in this run")


def next_version(prev):
    if not prev:
        return "1.0.0"
    a = prev.lstrip("v").split(".")
    return ".".join(a[:-1] + [str(int(a[-1]) + 1)])


def release(skill, note, gate, version=None):
    src = S.LIVE / skill
    if not (src / "SKILL.md").is_file():
        raise Refused(f"{skill} is not in skills-live")
    if [p for p in src.rglob("*sync-conflict*")]:
        raise Refused("sync-conflict files inside the skill; resolve them first")
    rows = S.read_rows()
    last = next((r for r in reversed(rows) if r["Skill"] == skill), None)
    if last and last["Checksum"] == S.checksum(src):
        return f"{skill} {last['Version']} is already released"
    if skill in GATED:
        feature_gate(gate, skill)
    if git("status", "--porcelain"):
        raise Refused(f"{REPO} has uncommitted changes")
    git("pull", "--rebase")
    dst = REPO / "skills" / skill
    if dst.is_dir():                                        # snapshot of what was released before this
        name = last["Version"] if last else "before-first-release"
        arch = OUT / "archive" / skill / name
        if not arch.exists():
            shutil.copytree(dst, arch)
    ver = version or next_version(last and last["Version"])
    if any(r["Skill"] == skill and r["Version"] == ver for r in rows):
        raise Refused(f"version {ver} already exists")
    vf = src / "VERSION"
    old_v = vf.read_bytes() if vf.is_file() else None
    try:
        vf.write_text(ver + "\n", encoding="utf-8", newline="\n")
        chk = S.checksum(src)
        if dst.exists():
            shutil.rmtree(dst)                              # git clone only; history + archive keep the old files
        for rel, p in S.skill_files(src):
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst / rel)
        git("add", "-A", "--", f"skills/{skill}")
        git("commit", "-m", f"{skill} {ver}: {note}")
        git("push")
    except Exception:                                       # nothing half-released: undo the version bump and the commit
        vf.write_bytes(old_v) if old_v is not None else vf.unlink(missing_ok=True)
        subprocess.run(["git", "-C", str(REPO), "reset", "--hard", "@{u}"], capture_output=True)
        raise
    sha = git("rev-parse", "HEAD")
    url = git("remote", "get-url", "origin").removesuffix(".git")
    OUT.mkdir(exist_ok=True)
    pkg = OUT / f"{skill}.skill"
    with zipfile.ZipFile(pkg, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, p in S.skill_files(src):
            z.write(p, f"{skill}/{rel}")
    if skill in GATED:
        (OUT / "archive" / skill).mkdir(parents=True, exist_ok=True)
        shutil.copy2(FEATURES, OUT / "archive" / skill / "AV_FEATURES.released.json")
    row = dict(zip(S.COLS, [datetime.date.today().isoformat(), skill, ver, note, chk, "pending", "pending",
                            f"[{sha[:7]}]({url}/commit/{sha})", "optional"]))
    S.write_rows(rows + [row])
    man = S.manifest(); man[skill] = chk
    S.atomic_write(S.MANIFEST, json.dumps(man, indent=1) + "\n")
    S.main(["--hook"])                                      # this machine marks itself done
    return f"released {skill} {ver}  {chk}  {url}/commit/{sha[:7]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("skill", nargs="?")
    ap.add_argument("--changed", action="store_true")
    ap.add_argument("--note", required=True)
    ap.add_argument("--gate")
    ap.add_argument("--version")
    a = ap.parse_args()
    if bool(a.skill) == a.changed:
        ap.error("give one skill name, or --changed")
    man = S.manifest()
    todo = [a.skill] if a.skill else [n for n, p in S.skills(S.LIVE).items() if man.get(n) != S.checksum(p)]
    rc = 0
    for n in todo:
        try:
            print(release(n, a.note, a.gate, a.version))
        except Refused as e:
            print(f"REFUSED {n}: {e}")
            rc = 1
    print("nothing changed" if not todo else "", end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())
