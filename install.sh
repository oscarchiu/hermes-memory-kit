#!/bin/sh
# Install hermes-memory-kit into ~/.hermes and an agent workspace.
#   ./install.sh [--workspace DIR] [--with-ask] [--dry-run]
# Safe to re-run: kit-owned files (skill, scripts) are updated; your files (memory-kit.env, the wiki,
# curation-prompt.md) are only created when missing, never overwritten.
# It does NOT create the cron job or change Hermes config: it prints the commands for you to run.
set -eu
KIT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
HERMES_HOME=${HERMES_HOME:-$HOME/.hermes}
ENV_FILE=$HERMES_HOME/memory-kit.env
WS=""
WITH_ASK=0
DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --workspace) WS=$2; shift 2 ;;
    --with-ask) WITH_ASK=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done

[ -d "$HERMES_HOME" ] || { echo "Hermes not found at $HERMES_HOME (set HERMES_HOME)" >&2; exit 1; }
if [ -z "$WS" ] && [ -f "$ENV_FILE" ]; then
  WS=$(. "$ENV_FILE"; echo "${MEMKIT_WORKSPACE:-}")
fi
WS=${WS:-$HOME/agent-workspace}
case "$WS" in /*) ;; *) WS=$(pwd)/$WS ;; esac
TODAY=$(date +%F)
MONTH=$(date +%Y-%m)

run() { if [ $DRY -eq 1 ]; then echo "  would: $*"; else "$@"; fi; }
say() { echo "• $*"; }

# 1. settings
if [ -f "$ENV_FILE" ]; then
  say "keep $ENV_FILE"
else
  say "create $ENV_FILE (workspace $WS)"
  if [ $DRY -eq 0 ]; then
    sed "s|^MEMKIT_WORKSPACE=.*|MEMKIT_WORKSPACE=$WS|" "$KIT/config/memory-kit.env.example" > "$ENV_FILE"
    chmod 600 "$ENV_FILE"
  fi
fi

# 2. skill + nightly pre-script (kit-owned: updated on every run)
say "install skill to $HERMES_HOME/skills/memory-kit"
run mkdir -p "$HERMES_HOME/skills/memory-kit/scripts" "$HERMES_HOME/scripts"
run cp "$KIT/skill/SKILL.md" "$HERMES_HOME/skills/memory-kit/SKILL.md"
run cp "$KIT/skill/scripts/recall.py" "$KIT/skill/scripts/funes.sh" "$HERMES_HOME/skills/memory-kit/scripts/"
run chmod +x "$HERMES_HOME/skills/memory-kit/scripts/recall.py" "$HERMES_HOME/skills/memory-kit/scripts/funes.sh"
say "install $HERMES_HOME/scripts/memory-curation.sh"
run cp "$KIT/scripts/memory-curation.sh" "$HERMES_HOME/scripts/memory-curation.sh"
run chmod +x "$HERMES_HOME/scripts/memory-curation.sh"

# 3. workspace
run mkdir -p "$WS/memory" "$WS/memory-kit"
run cp "$KIT/scripts/wiki-lint.py" "$WS/memory-kit/wiki-lint.py"
if [ -f "$WS/memory-kit/curation-prompt.md" ]; then
  say "keep $WS/memory-kit/curation-prompt.md"
else
  say "create $WS/memory-kit/curation-prompt.md"
  run cp "$KIT/templates/curation-prompt.md" "$WS/memory-kit/curation-prompt.md"
fi
if [ -e "$WS/wiki" ]; then
  say "keep existing $WS/wiki"
else
  say "create $WS/wiki from the template"
  if [ $DRY -eq 0 ]; then
    cp -R "$KIT/templates/wiki" "$WS/wiki"
    mkdir -p "$WS/wiki/log" "$WS/wiki/attachments"
    find "$WS/wiki" -name '*.md' -exec sed -i.bak "s/2000-01-01/$TODAY/g" {} \; -exec rm -f {}.bak \;
    printf -- '- %s [[index]]: wiki created by hermes-memory-kit\n' "$TODAY" > "$WS/wiki/log/$MONTH.md"
    printf -- '- [[%s]]\n' "$MONTH" >> "$WS/wiki/log.md"
  fi
fi

# 4. optional ask-memory profile pieces
if [ $WITH_ASK -eq 1 ]; then
  say "install $HERMES_HOME/memory-kit/ask.py (plugin + SOUL stay in $KIT/ask/, see README)"
  run mkdir -p "$HERMES_HOME/memory-kit"
  run cp "$KIT/ask/ask.py" "$HERMES_HOME/memory-kit/ask.py"
fi

cat <<EOF

Done. Next steps (nothing below has been run for you):

1. Tell your agent about the kit: add this line to the workspace rules file ($WS/.hermes.md or AGENTS.md):
   "Memory: follow skill memory-kit. Write today's notes to memory/YYYY-MM-DD.md; current state lives in wiki/."

2. Create the nightly curation job (pick your model, time zone and delivery target).
   Installed into a non-default profile? Add -p <profile> to every hermes command below.
   hermes cron create "0 3 * * *" "Read memory-kit/curation-prompt.md in the workspace and do it." \\
     --name "Nightly memory curation" --script memory-curation.sh --workdir "$WS" \\
     --model <your-strongest-model> --timezone "Your/Zone" --deliver local
   --workdir must stay the same as MEMKIT_WORKSPACE in $ENV_FILE.
   Use your strongest model for this job (README: "Choosing the curation model").

3. Check it: find the id with \`hermes cron list\`, run \`hermes cron run <id>\`,
   then read the newest file in ~/.hermes/cron/output/<id>/.

Optional: semantic search over past chats with funes, and the ask-memory profile: see README.
EOF
