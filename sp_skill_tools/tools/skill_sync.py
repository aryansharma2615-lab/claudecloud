"""One live skills folder. Runs on Windows and Mac, from a SessionStart hook. Never deletes anything.

  python skill_sync.py --init    once, on the PC: fill skills-live from the user skills folder, write the manifest, link
  python skill_sync.py --hook    every session start: link (or copy), flag conflicts, mark this machine done. Always exits 0
  python skill_sync.py           same as --hook, but exits 1 when something needs attention

Safety: a machine links only when every skill in skills-live matches LIVE_MANIFEST.json, so a half-finished
Syncthing transfer can never replace a working skills folder.
"""
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

for _s in (sys.stdout, sys.stderr):                       # Windows consoles default to cp1252
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(os.environ.get("SP_CLAUDE_ROOT") or Path(__file__).resolve().parents[1])
LIVE = ROOT / "skills-live"
MANIFEST = LIVE / "LIVE_MANIFEST.json"
VERSIONS = ROOT / "SKILL_VERSIONS.md"
USER = Path(os.environ.get("SP_USER_SKILLS") or Path.home() / ".claude" / "skills")
MACHINE = os.environ.get("SP_MACHINE") or {"Windows": "PC", "Darwin": "Mac"}.get(platform.system(), platform.system())
COLS = ["Date", "Skill", "Version", "What changed", "Checksum", "PC", "Mac", "GitHub", "Account"]
SKIP = {".DS_Store", "Thumbs.db", "__pycache__", ".stfolder", ".git"}
TEXT = {".md", ".py", ".js", ".css", ".html", ".json", ".txt", ".yaml", ".yml", ".sh", ".svg"}


def skill_files(d):
    for p in sorted(Path(d).rglob("*"), key=lambda q: q.relative_to(d).as_posix()):
        rel = p.relative_to(d)
        if p.is_file() and not (set(rel.parts) & SKIP) and "sync-conflict" not in p.name and p.suffix != ".bak":
            yield rel.as_posix(), p


def checksum(d):
    """MUST match skill_audit.py. That file was not available when this was written: on the PC, compare the two on
    one skill and, if they differ, replace this body with skill_audit's method. Path- and newline-independent."""
    h = hashlib.sha256()
    for rel, p in skill_files(d):
        data = p.read_bytes()
        if p.suffix.lower() in TEXT:
            data = data.replace(b"\r\n", b"\n")
        h.update(rel.encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()[:16]


def skills(folder):
    return {p.name: p for p in sorted(Path(folder).iterdir())
            if p.is_dir() and (p / "SKILL.md").is_file()} if Path(folder).is_dir() else {}


def atomic_write(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def write_manifest():
    atomic_write(MANIFEST, json.dumps({n: checksum(p) for n, p in skills(LIVE).items()}, indent=1) + "\n")


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.is_file() else {}


def stamp():
    return datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def is_linked():
    try:
        return USER.exists() and os.path.samefile(USER, LIVE)
    except OSError:
        return False


def make_link():
    if os.environ.get("SP_FORCE_COPY"):
        raise OSError("link disabled for testing")
    if platform.system() == "Windows":
        r = subprocess.run(["cmd", "/c", "mklink", "/J", str(USER), str(LIVE)], capture_output=True, text=True)
        if r.returncode:
            raise OSError((r.stderr or r.stdout).strip())
    else:
        os.symlink(LIVE, USER, target_is_directory=True)
    if not is_linked():
        raise OSError("link was made but does not reach skills-live")


def copy_mode(log):
    """Fallback: copy changed skills, checksum-checked. The replaced copy goes to the backup folder."""
    USER.mkdir(parents=True, exist_ok=True)
    bak = USER.parent / f"skills-backup-{stamp()}"
    for n, src in skills(LIVE).items():
        dst, want = USER / n, checksum(src)
        if dst.is_dir() and checksum(dst) == want:
            continue
        new = USER.parent / f".incoming-{n}-{stamp()}"
        shutil.copytree(src, new)
        if checksum(new) != want:
            log.append(f"ATTENTION: {n} changed while copying, left the old copy in place")
            continue
        if dst.exists():
            bak.mkdir(exist_ok=True)
            os.replace(dst, bak / n)
        os.replace(new, dst)
        log.append(f"copied {n}")


def ensure_linked(log):
    live, man = skills(LIVE), manifest()
    if not live or not man:
        log.append("ATTENTION: skills-live is empty or has no manifest yet, nothing changed")
        return False
    if is_linked():
        return True
    bad = [n for n, c in man.items() if n not in live or checksum(live[n]) != c]
    if bad:
        log.append(f"ATTENTION: skills-live not fully synced or released yet ({', '.join(bad[:5])}), nothing changed")
        return False
    USER.parent.mkdir(parents=True, exist_ok=True)
    bak = None
    if USER.is_symlink() or USER.exists():
        for n, p in skills(USER).items():                  # a skill only this machine has must not disappear
            if n not in live:
                shutil.copytree(p, LIVE / n)
                log.append(f"ATTENTION: {n} existed only on {MACHINE}; added to skills-live, needs a release")
            elif checksum(p) != man[n]:
                log.append(f"note: {n} differed on {MACHINE}; live version wins, old one is in the backup")
        bak = USER.parent / f"skills-backup-{stamp()}"
        try:
            os.replace(USER, bak)
        except OSError as e:
            log.append(f"cannot move the old skills folder ({e}); using copies")
            copy_mode(log)
            return True
    try:
        make_link()
        log.append(f"linked {USER} -> {LIVE}" + (f" (old folder kept at {bak})" if bak else ""))
    except OSError as e:
        if bak and not USER.exists():
            os.replace(bak, USER)
        log.append(f"link failed ({e}); using copies")
        copy_mode(log)
    return True


# ---------------- SKILL_VERSIONS.md ----------------
def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def read_rows():
    if not VERSIONS.is_file():
        return []
    out = [cells(x) for x in VERSIONS.read_text(encoding="utf-8").splitlines() if x.startswith("|")]
    return [dict(zip(COLS, r)) for r in out if len(r) == len(COLS) and r[0] != COLS[0] and not r[0].startswith("-")]


def write_rows(rows):
    line = lambda c: "| " + " | ".join(str(x).replace("|", "/").replace("\n", " ") for x in c) + " |"
    atomic_write(VERSIONS, "\n".join(["# Skill versions", "", line(COLS), line(["---"] * len(COLS))]
                                     + [line([r[c] for c in COLS]) for r in rows]) + "\n")


def mark_done(log):
    if MACHINE not in COLS:
        return
    rows, latest, changed = read_rows(), {}, False
    for r in rows:
        latest[r["Skill"]] = r
    here = skills(USER)
    for r in rows:
        if r[MACHINE] != "pending":
            continue
        top = latest[r["Skill"]]
        if r["Skill"] in here and checksum(here[r["Skill"]]) == top["Checksum"]:
            r[MACHINE] = "done " + datetime.date.today().isoformat() if r is top else f"done (via {top['Version']})"
            changed = True
        else:
            log.append(f"PENDING on {MACHINE}: {r['Skill']} {r['Version']}")
    if changed:
        write_rows(rows)


def flags(log):
    for p in [*LIVE.rglob("*sync-conflict*"), *ROOT.glob("SKILL_VERSIONS*sync-conflict*")]:
        log.append(f"ATTENTION: sync conflict {p.relative_to(ROOT)}")
    man = manifest()
    for n, p in skills(LIVE).items():
        if man.get(n) != checksum(p):
            log.append(f"ATTENTION: {n} is changed but not released; run tools/skill_release.py {n}")


def init(log):
    LIVE.mkdir(parents=True, exist_ok=True)
    if not is_linked():
        for n, p in skills(USER).items():
            if not (LIVE / n).exists():
                shutil.copytree(p, LIVE / n)
                log.append(f"added {n} to skills-live")
    write_manifest()


def main(argv):
    log = []
    try:
        if "--init" in argv:
            init(log)
        if ensure_linked(log):
            mark_done(log)
            flags(log)
    except Exception as e:                                 # a hook must never block a session
        log.append(f"ATTENTION: skill_sync stopped: {type(e).__name__}: {e}")
    print("\n".join("[skills] " + x for x in log) or f"[skills] {MACHINE}: all skills live and up to date")
    return int("--hook" not in argv and any("ATTENTION" in x for x in log))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
