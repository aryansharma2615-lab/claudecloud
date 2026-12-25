# AV v8: notes for the run on the Windows PC (written in the cloud, 2026-12-24)

Read after the main v8 prompt and its PART E change / PART F. Nothing here replaces them.

## Settle before writing code
1. **There is already a "v8".** Branch `sp-av-v8` of this repo (last commit 2026-10-04, `sp_av_v6_bundle/engine/`) has its own
   `viewer_template_motion_v8.html`, `build_av_v8.py`, `calc_v8.py` and `verify_av_v9.py`. It forked at v7.4; the PC line went on
   to v7.26. Build on v7.26. Check whether its calculations are already in the PC line before writing the Test tab.
   Keep it, renamed (for example `cloud-v8`), so two files are never both "v8".
2. **The AV skill exists in different versions.** `SKILL.md` is 8,981 bytes in the `sp-skills` repo and 26,336 bytes in the Claude
   account. Compare both with the PC copy before filling skills-live, or an old one becomes the source of truth.
3. **"Farmhand" here is a different machine.** This repo holds a rail-mounted SCARA arm (D241-D255). The pusher + tray + flex station
   is not in it; only D249 (clear plates offline at a flex station) carries over.
4. **Check the servo torque before any flex-station CAD.** Bending a whole flat plate to radius R needs M = E*w*t^3/(12*R).
   With E = 193 GPa, t = 0.5 mm (H2S figure from a search result; Ender thickness is a guess), R = 200 mm:
   H2S plate (355 mm wide) 3.6 N·m, Ender sheet (235 mm) 2.4 N·m. An SG90 stalls at about 0.18 N·m (1.8 kgf·cm).
   Holding at 50 % of stall that is roughly 40:1 (H2S) or 27:1 (Ender) before gear losses. Measure the real force first.

## Tools (tested on Linux with two fake machines, never yet on Windows or a real Mac)
- Copy `tools/skill_sync.py` and `tools/skill_release.py` to `Claude\tools\`; merge `settings.hook.json` into `Claude\.claude\settings.json`.
- `checksum()` in skill_sync.py must match `skill_audit.py`. Compare on one skill; if different, replace the function body.
- Order: back up, then `python tools\skill_sync.py --init`, then open a NEW Claude Code session and prove /sp-assembly-viewer loads.
- Keep the `sp-skills` git clone outside the Syncthing folder (`%USERPROFILE%\sp-skills`, or set SP_SKILLS_REPO).
- The verifier must write the results file described at the top of skill_release.py.
- `cad-assembly-viewer`, and account-only skills (sp-long-run, sp-meme-reel, sp-reel-quality, sp-toon-shorts), are not all in the repo.

## Limits to know
- The hook is in the Claude folder's settings, so the Mac fixes itself when Claude Code is opened **in the Claude folder**, not elsewhere.
- Skills linked during a session start may only show up in the next session.
- Releasing is a CLAUDE.md rule, not a hook: a hook would also release half-finished edits. The start-up check reports anything
  changed but unreleased, so a skipped release is visible.

## Farmhand demo changed (2026-12-25)
Skip Part B's plate swapper / pusher / flex station. The robot is now SP Arm 1: see `docs/ARM_1.md` and `av/sp_arm1.html`.
