"""Checks a crib-log tree with xverify's reader (section 7.3), which shares no code with crib.

    python -I check_log.py --xverify <xverify.py> --log <tree> [--base <tree>]

With --base (a pull request): the change from base to log may only add cosignature lines to
checkpoints/<size> and add or extend fresh/<size>. A witness pull request that removes or
rewrites anything else, including another witness's cosignature, fails, since a verifier
cannot see evidence that is missing. For witnesses listed in witnesses.txt (taken from base,
so a pull request cannot add itself), cosignatures are also verified: a new one must verify,
and a valid one on a checkpoint is never replaced. In fresh/, which holds each witness's newest
refresh (section 7.2), a valid one may only give way to a later one, or to a right one when its
own time is ahead of the clock. Then the whole log must read as valid.

Only reads files. Run it from the base branch, never from the pull request.
"""
import argparse
import importlib.util
import os
import re
import sys
import time

ORIGIN = "cribprotocol.com/log/test-1"
LOG_KEY = "ed25519:f275631534b7859a3700112e2911816b81ddb97e0b0f7fd576c7f27d12e89349"


def tree(root: str) -> dict[str, bytes]:
    out = {}
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x != ".git"]
        for n in names:
            p = os.path.join(d, n)
            if os.path.islink(p):
                out[os.path.relpath(p, root).replace(os.sep, "/")] = b"<symlink>"
                continue
            with open(p, "rb") as f:
                out[os.path.relpath(p, root).replace(os.sep, "/")] = f.read()
    return out


def registered(xv, text: str) -> dict[str, bytes]:
    """witnesses.txt: one "<name> ed25519:<hex>" per line, # for comments."""
    out = {}
    for ln in text.splitlines():
        f = ln.split("#", 1)[0].split()
        if not f:
            continue
        if len(f) != 2 or not xv.name_ok(f[0]) or not xv.key_ok(f[1]) or f[0] in out:
            raise ValueError(f"witnesses.txt: bad line {ln!r}")
        out[f[0]] = xv.key_bytes(f[1])
    return out


def changes(xv, old: dict, new: dict, log_hash: bytes, wits: dict[str, bytes], now: int) -> list[str]:
    problems = []
    ahead = now + 300  # readers ignore a cosignature timed later than this (section 7.3)

    def valid(text: str, line, name: str) -> bool:
        return xv.cosigned_at((text, [line]), name, wits[name]) is not None

    def lines_kept(p: str) -> None:
        a, b = xv.parse_note(old[p]), xv.parse_note(new[p])
        if a is None or b is None or a[0] != b[0]:
            problems.append(f"{p}: not the same note with lines added")
            return
        fresh = p.startswith("fresh/")
        # What a reader takes from each registered witness: the time on its first line. Comparing
        # that, not only the lines, also catches a valid line put in front of another.
        for n in wits:
            was, then = xv.cosigned_at(a, n, wits[n]), xv.cosigned_at(b, n, wits[n])
            if was is None or then == was:
                continue
            if not (fresh and then is not None and (then > was or then <= ahead < was)):
                problems.append(f"{p}: changes or removes the valid cosignature of {n!r}")
        for n, h, blob in a[1]:
            if (n, h, blob) in b[1]:
                continue
            # A registered witness's valid line on a checkpoint is evidence: it is never replaced
            # or removed. In fresh/ it gives way to a newer one, checked above.
            if not fresh and n in wits and valid(a[0], (n, h, blob), n):
                problems.append(f"{p}: changes or removes the valid cosignature of {n!r}")
                continue
            # crib witness cosign replaces a line of its own name and key hash that does not
            # verify (a decoy or damage); anything else going missing is evidence removed.
            if n == ORIGIN and h == log_hash:
                problems.append(f"{p}: the log operator's signature changed")
            elif not any(n == n2 and h == h2 for n2, h2, _ in b[1]):
                problems.append(f"{p}: removes the cosignature of {n!r}")
        for n, h, blob in b[1]:
            if (n, h, blob) not in a[1] and (len(blob) != 72 or (n == ORIGIN and h == log_hash)):
                problems.append(f"{p}: adds a line that is not a witness cosignature")
            elif (n, h, blob) not in a[1] and n in wits and not valid(b[0], (n, h, blob), n):
                problems.append(f"{p}: adds a cosignature for {n!r} that does not verify with its registered key")

    for p in sorted(old.keys() | new.keys()):
        if old.get(p) == new.get(p):
            continue
        if p not in new:
            problems.append(f"{p}: removed")
        elif re.fullmatch(r"checkpoints/(0|[1-9][0-9]*)", p) and p in old:
            lines_kept(p)
        elif m := re.fullmatch(r"fresh/(0|[1-9][0-9]*)", p):
            cp = new.get("checkpoints/" + m[1])
            f, c = xv.parse_note(new[p]), (xv.parse_note(cp) if cp else None)
            if f is None or c is None or f[0] != c[0]:
                problems.append(f"{p}: not a copy of checkpoints/{m[1]}")
            elif p in old:
                lines_kept(p)
        else:
            problems.append(f"{p}: a witness pull request may only add cosignatures to checkpoints/ and fresh/")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--xverify", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--base")
    a = ap.parse_args()
    spec = importlib.util.spec_from_file_location("xverify", a.xverify)
    xv = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(xv)
    log_key = xv.key_bytes(LOG_KEY)

    problems, now = [], int(time.time())
    if a.base:
        old = tree(a.base)
        wits = registered(xv, old.get("witnesses.txt", b"").decode("utf-8"))
        problems = changes(xv, old, tree(a.log), xv.keyhash(ORIGIN, 0x01, log_key), wits, now)
    try:
        log = xv.read_log(a.log, ORIGIN, log_key, {}, now)
        print(f"log reads as valid: {len(log['entries'])} entries")
    except xv.Refused as e:
        problems.append(f"log refused: {e}")
    for p in dict.fromkeys(problems):
        print("FAIL", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
