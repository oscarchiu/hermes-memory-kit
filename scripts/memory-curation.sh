#!/bin/bash
# Pre-script for the nightly "memory curation" Hermes cron job (install to ~/.hermes/scripts/).
# Lists the daily notes changed since the last finished run and snapshots MEMORY.md / USER.md first,
# so a bad night can be rolled back by copying the snapshot back.
# Always prints something, so the job reports every night: NO_NOTES, or the list of notes.
# The agent moves the START file to the MARK file when it finishes (see templates/curation-prompt.md).
set -u
HERMES_HOME=${HERMES_HOME:-$HOME/.hermes}
[ -f "$HERMES_HOME/memory-kit.env" ] && . "$HERMES_HOME/memory-kit.env"
WS=${MEMKIT_WORKSPACE:?set MEMKIT_WORKSPACE in $HERMES_HOME/memory-kit.env}
KEEP=${MEMKIT_SNAPSHOTS:-14}
STATE=$HERMES_HOME/memory-kit/state
MARK=$STATE/curation-last
START=$STATE/curation-start
SNAPS=$HERMES_HOME/memory-kit/snapshots
LOG=$HERMES_HOME/logs/memory-curation.log
cd "$WS" || { echo "workspace not found: $WS"; exit 1; }
mkdir -p "$STATE" "$SNAPS" "$(dirname "$LOG")" memory

if [ -f "$MARK" ]; then
  notes=$(find memory -maxdepth 1 -name '20*.md' -newer "$MARK" | sort)
else
  notes=$(find memory -maxdepth 1 -name '20*.md' -mtime -2 | sort)
fi
{ echo "== $(date '+%F %T')"; echo "${notes:-NO_NOTES}"; } >> "$LOG"
if [ -z "$notes" ]; then
  echo "NO_NOTES"
  exit 0
fi

touch "$START"
snap="$SNAPS/$(date +%F-%H%M)"
mkdir -p "$snap" || { echo "memory snapshot failed ($snap)"; exit 1; }
for f in MEMORY.md USER.md; do
  [ -f "$HERMES_HOME/memories/$f" ] || continue
  cp -p "$HERMES_HOME/memories/$f" "$snap/" || { echo "memory snapshot failed ($snap/$f)"; exit 1; }
done
# keep the newest $KEEP snapshots
ls -1d "$SNAPS"/20* 2>/dev/null | sort -r | tail -n +$((KEEP + 1)) | while read -r d; do rm -rf "$d"; done

echo "Daily notes to read this run:"
printf '%s\n' $notes | sed 's/^/- /'
echo
echo "Memory snapshot: $snap"
echo "start file: $START"
echo "mark file: $MARK"
