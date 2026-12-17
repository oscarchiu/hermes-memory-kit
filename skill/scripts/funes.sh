#!/bin/sh
# Optional semantic search over Hermes history with funes (https://github.com/huggingface/funes):
# local hybrid search + reranker, no API key, no network after the models are downloaded.
#   funes.sh index                 refresh: state.db -> turns spool -> funes index (incremental)
#   funes.sh recall "question" [-k 8]
#   funes.sh get <session> --from N --to M   read turns around a hit (copy the `→ get …` line)
#   funes.sh <any funes subcommand> ...
# Settings come from ~/.hermes/memory-kit.env (see config/memory-kit.env.example):
#   MEMKIT_FUNES_CONVERT  path to funes-integrations/hermes/plugin/convert.py (required for `index`)
#   MEMKIT_FUNES_DATA     where the index, spool and models live (default ~/.local/share/memory-kit/funes)
# The index and spool hold your private conversations: keep MEMKIT_FUNES_DATA out of any synced or
# published folder.
set -eu
HERMES_HOME=${HERMES_HOME:-$HOME/.hermes}
[ -f "$HERMES_HOME/memory-kit.env" ] && . "$HERMES_HOME/memory-kit.env"
DATA=${MEMKIT_FUNES_DATA:-$HOME/.local/share/memory-kit/funes}
export HF_HOME="${MEMKIT_HF_HOME:-$DATA/hf-home}"
export FUNES_HOME="$DATA/index"
SPOOL="$DATA/spool"
FUNES=${MEMKIT_FUNES_BIN:-$(command -v funes || echo "$HOME/.local/bin/funes")}
PY=${MEMKIT_PYTHON:-python3}
[ -x "$FUNES" ] || { echo "funes not found: install it (https://github.com/huggingface/funes) or set MEMKIT_FUNES_BIN" >&2; exit 1; }
mkdir -p "$SPOOL" "$FUNES_HOME"
chmod 700 "$DATA" 2>/dev/null || true

cmd=${1:-}
[ -n "$cmd" ] || { sed -n '2,12p' "$0"; exit 2; }
shift
case "$cmd" in
index)
    CONVERT=${MEMKIT_FUNES_CONVERT:-}
    [ -n "$CONVERT" ] && [ -f "$CONVERT" ] || {
        echo "set MEMKIT_FUNES_CONVERT to funes-integrations/hermes/plugin/convert.py (see README)" >&2; exit 1; }
    "$PY" -I "$CONVERT" "$HERMES_HOME/state.db" "$SPOOL" >/dev/null
    if [ -d "$FUNES_HOME/memory" ]; then
        "$FUNES" index --yes "$SPOOL" "$@"
    else
        "$FUNES" index --yes --multilingual "$SPOOL" "$@"
    fi
    ;;
*)
    exec "$FUNES" "$cmd" "$@"
    ;;
esac
