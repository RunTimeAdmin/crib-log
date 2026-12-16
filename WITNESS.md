# Witnessing this log

**This is the test log `cribprotocol.com/log/test-1`.** Its key will be replaced, so witnessing it is a trial run for you and for the tools.

A witness keeps its own copy of the log and, on a schedule, cosigns the latest checkpoint. A cosignature says: *at this time I saw this log at this size, and it only ever grew.* It says nothing about whether any sidecar in the log is right. What it gives readers:

- **A time bound.** A sidecar under a checkpoint you cosigned existed no later than your cosignature (spec 7.2).
- **A fork alarm.** If the operator rewrites or shrinks the log, or strips your cosignature, your next run refuses and says why (spec 7.3).
- **Freshness.** Recent cosignatures tell readers they have a current copy, not an old one that hides later withdrawals.

You need git, the [GitHub CLI](https://cli.github.com/) signed in, and Go 1.27.5 or later.

## Set up once

1. Install `crib`, pinned to a reviewed commit:

   ```
   go install github.com/RunTimeAdmin/cribprotocol/cmd/crib@d12156f527f3645ef6b8fdd5ba60489222bc3fab
   ```

2. Make a folder for the witness, outside any repository, and a key in it:

   ```
   mkdir -p ~/crib-witness
   crib keygen --out ~/crib-witness/witness.key
   chmod 600 ~/crib-witness/witness.key
   ```

   It prints `public key: ed25519:...`. The key is unencrypted so a scheduled run can use it; keep that folder readable by you only. To encrypt it instead, use `--encrypt` and point `CRIB_PASSPHRASE_FILE` at a file only you can read, or hold the key in ssh-agent (see `crib` with no arguments).

3. Fork this repository on GitHub, then clone your fork for the witness alone:

   ```
   git clone https://github.com/<you>/crib-log ~/crib-witness/crib-log
   git -C ~/crib-witness/crib-log remote add upstream https://github.com/RunTimeAdmin/crib-log.git
   ```

4. Pick a witness name: your GitHub login works (no spaces or `+`). Open an issue here with the name and your public key. Also put the key somewhere only you control, such as your GitHub profile, so readers can check it is yours and not just the operator's word. The operator adds you to [witnesses.txt](witnesses.txt), and from then on the log check verifies your cosignatures.

## Each run

Run this once a day (cron, a systemd timer, or Task Scheduler with Git Bash). Fill in the first two lines.

```sh
#!/bin/sh
set -eu
NAME=your-witness-name
W=$HOME/crib-witness
ORIGIN=cribprotocol.com/log/test-1
LOGKEY=ed25519:f275631534b7859a3700112e2911816b81ddb97e0b0f7fd576c7f27d12e89349

cd "$W/crib-log"
# One pull request at a time: the next run checks that your last cosignature is in the log,
# and refuses if it is not. So wait while the last one is still open.
if [ -n "$(gh pr list --repo RunTimeAdmin/crib-log --author @me --state open --json number --jq '.[].number')" ]; then
  echo "last cosignature not merged yet; skipping this run"
  exit 0
fi
git fetch -q upstream
git checkout -q -B cosign upstream/main
crib witness cosign --dir . --origin "$ORIGIN" --log-key "$LOGKEY" \
  --name "$NAME" --key "$W/witness.key" --state "$W/state.json"
git add -A
git commit -q -m "witness $NAME: cosign"
git push -q -f origin cosign
gh pr create --repo RunTimeAdmin/crib-log --head "$(gh api user --jq .login):cosign" \
  --title "witness $NAME: cosign" --body "Cosignature from witness $NAME."
```

The state file and its `.lock` stay in `~/crib-witness`, never in the log. Back up the state file: it is how your witness remembers what it already cosigned.

Each pull request runs the **log check** ([.github/check_log.py](.github/check_log.py), with an independent reader pinned from the Crib repo). It fails unless the change only adds cosignatures to `checkpoints/` and `fresh/`, removes nobody's evidence, and leaves a valid log. Cosignatures of registered witnesses must verify. In `fresh/`, your daily refresh replaces your last one, and only a later one may. The operator merges only when it passes. The operator cannot forge your cosignature, only leave it out, and leaving it out stops your next run with a message saying so.

## When a run refuses

Don't work around it: a refusal is the alarm you are there to raise. Open an issue with the message. The ones that matter:

- *not signed by the pinned log key*, *origin is ..., this witness watches ...*: this is not the log you agreed to watch.
- *entries.txt does not match the latest checkpoint*, *log shrank from ... entries*, *history was rewritten*: the log was rewritten.
- *state file belongs to a different log or log key*: your state file is for another log; check your settings.
- *the checkpoint this witness cosigned last time ... is gone*: your evidence was taken out.
- *cosignature ... has been removed*, or *has been replaced by a line ... that does not verify*: your evidence was taken out or damaged, or your last pull request was closed without merging. If it was only the pull request, rerun once with `--resubmit`: it puts your cosignature back from your state file, with its original time, and you open a new pull request. Never add `--resubmit` to the daily script.
- *the clock reads ..., before this witness's last cosignature at T*, or *more than 48 hours after* it: check this machine's clock first. If it was wrong, fix it, and nothing is wrong with the log. If it is right (your clock was ahead when you made the last cosignature, or the witness simply has not run for two days), rerun once with `--clock-checked T`, using the time from the message. It must match exactly, so a copy left in the script cannot pass a later jump.

## Stopping

Open an issue saying you have stopped. If your key leaks, say so at once: readers should drop it from their policies.
