#!/usr/bin/env python3
"""tools/pod/nova_sessions.py <pod id> [dest]  -- pull every game session log + the play recordings off a Nova pod (2026-12-06).

Why: Refael's Energy Dance play (pod bz86cl3kod4uea) left NO log - the page logged nothing to the pod and the pod was deleted.
Now every game page sends its log to the pod (shared/session-log.js -> pod/rt_lk.py POST /slog/<sid>), the pod keeps it on
Nova's network volume (NOVA_SESSIONS_DIR, survives the pod) and its :8099 results server shows that folder as /sessions/.
This tool copies, from https://<pod>-8099.proxy.runpod.net/:
    sessions/<YYYY-MM-DD>/<game>-<sid>.jsonl + .summary.json   (every play on the volume, not only this pod's)
    play-*.mp4                                                  (the players' own recordings, freeze4 `rec` flag)
    energy-proof*.mp4 / energy-proof*.png / energy-proof.log   (the pod's own Energy Dance proof, when it ran)
into /home/claude/work/sessions/<pod>/ (or dest) and prints a one-look line per session.
Called by tools/pod/nova_play.py before EVERY terminate (nova_go.py's kill_pod and `nova_play.py terminate`), so the logs
are pulled whoever stops the pod. A file already pulled with the same size is skipped. Never raises (a pull must not block
a delete): errors are printed and the exit code is 1.
"""
import html.parser, json, os, re, sys, urllib.request

UA = {"User-Agent": "nova-final/1.0"}          # the RunPod proxy answers 403 to Python's default User-Agent
ROOT = os.environ.get("NOVA_SESSIONS_LOCAL", "/home/claude/work/sessions")


class _Links(html.parser.HTMLParser):
    def __init__(self): super().__init__(); self.out = []
    def handle_starttag(self, tag, a):
        if tag == "a":
            h = dict(a).get("href") or ""
            if h and not h.startswith(("?", "/", "http", "..")): self.out.append(h)


def _get(url, t=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=t) as r: return r.read()


def _links(url):
    p = _Links(); p.feed(_get(url, 20).decode("utf-8", "replace")); return p.out


def _walk(base, rel=""):
    """every file under base/rel (python http.server directory listings)"""
    for h in _links(base + rel):
        h2 = urllib.request.unquote(h)
        if h2.endswith("/"): yield from _walk(base, rel + h)
        else: yield rel + h


def one_look(path):
    try: s = json.load(open(path))
    except Exception as e: return f"{os.path.basename(path)}: unreadable ({e})"
    sc = " > ".join(str(x[1]) for x in s.get("screens") or [])
    sco = s.get("score"); sco = {k: sco.get(k) for k in ("stars", "fires", "counts", "bestCombo") if k in sco} if isinstance(sco, dict) else sco
    fps = s.get("fps") or {}
    return (f"{s.get('game')} {s.get('sid')} | {s.get('screen', {}).get('w')}x{s.get('screen', {}).get('h')} | {s.get('lines')} lines, "
            f"{s.get('first_t')}-{s.get('last_t')} s, ended: {s.get('how_it_ended')} | screens: {sc or '-'} | audio_ok={s.get('audio_ok')} | "
            f"fps median {fps.get('median')} min {fps.get('min')} | voice lines {s.get('voice_lines')} | score {sco} | errors {len(s.get('errors') or [])}")


def pull(pid, dest=None, quiet=False):
    """-> (number of files pulled, list of summary lines). Never raises."""
    base = f"https://{pid}-8099.proxy.runpod.net/"
    dest = dest or os.path.join(ROOT, pid); os.makedirs(dest, exist_ok=True)
    got, errs, files = 0, 0, []
    try:
        top = _links(base)
        files += [f for f in top if re.fullmatch(r"(play-[0-9A-Za-z_-]+\.mp4|energy-proof[0-9A-Za-z_.-]*\.(mp4|png|log|json)|STAGES)", urllib.request.unquote(f))]
        if "sessions/" in top: files += list(_walk(base, "sessions/"))   # _walk already returns "sessions/<day>/<file>"
        else: print(f"nova_sessions: {pid} has no sessions/ folder (an older build, or nothing was played)", flush=True)
    except Exception as e:
        print(f"nova_sessions: {pid} results server not readable: {str(e)[:120]}", flush=True); return 0, []
    for f in files:
        name = urllib.request.unquote(f); out = os.path.join(dest, name)
        try:
            b = _get(base + f, 300)
            if os.path.exists(out) and os.path.getsize(out) == len(b) and not name.endswith(".summary.json") and not name.endswith(".jsonl"): continue
            os.makedirs(os.path.dirname(out), exist_ok=True); open(out, "wb").write(b); got += 1
        except Exception as e: errs += 1; print("nova_sessions: MISS", name, str(e)[:100], flush=True)
    looks = [one_look(os.path.join(dp, f)) for dp, _, fs in os.walk(os.path.join(dest, "sessions")) for f in sorted(fs) if f.endswith(".summary.json")]
    if not quiet:
        print(f"nova_sessions: {pid}: {got} files pulled ({errs} missed) -> {dest}", flush=True)
        for l in looks: print("  ", l, flush=True)
    return got, looks


if __name__ == "__main__":
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    n, looks = pull(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
    sys.exit(0 if (n or looks) else 1)
