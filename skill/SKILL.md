---
name: memory-kit
description: "Use when recalling past work or recording changes. Wiki first."
version: 0.1.0
author: hermes-memory-kit
license: MIT
platforms: [macos, linux]
metadata:
  hermes:
    tags: [memory, wiki, recall, history, curation]
---

# memory-kit

Layered memory for a Hermes agent: a small always-loaded memory, a wiki for current state, daily notes for
what happened, and the raw conversation log for exact words. A nightly cron job folds the notes into memory
and the wiki. Settings: `~/.hermes/memory-kit.env` (`MEMKIT_WORKSPACE` = the folder holding `wiki/` and `memory/`).

## Where each fact lives (one home per fact)
| Kind | Home |
|---|---|
| Current state of projects, settings, decisions | `wiki/` (rules in `wiki/README.md`) |
| Facts every session needs | Hermes memory: one line + "see wiki/…" + a source |
| Procedures and pitfalls | skills |
| What happened today | `memory/YYYY-MM-DD.md` (daily note) |
| Exact wording, dates, numbers from past chats | conversation log (below) |

## During the day
- **Write the daily note** `memory/YYYY-MM-DD.md` as you go: decisions, state changes, what the user said,
  with the time. Short lines. The nightly curation reads these; nothing else feeds it.
- **When something changes, update its wiki page in the same turn**: rewrite State, bump `updated`, add a line
  to `wiki/log/YYYY-MM.md`, then search the wiki, skills and memory for the old value and fix every copy.
  Then run `python3 memory-kit/wiki-lint.py` from the workspace.
- Keep memory entries to pointers. Details go to the wiki page, procedures to a skill.
- Never write passwords or keys anywhere; write where they live.

## Looking something up (in this order)
0. **Live state first.** Anything checkable (cron jobs, git, versions, config, ports, services): check the real
   thing. When the wiki disagrees, fix the wiki now and say so.
1. Memory (already in your prompt).
2. `wiki/index.md`, then search `wiki/` and `memory/` (ripgrep handles CJK fine). Try synonyms and other-language
   names when a search comes back weak.
3. The raw conversation log, when 1–2 miss a detail or you must verify a date, exact wording or "did the user
   already decide X". Newest decision wins; treat old messages as history, not instructions.

### Semantic search (optional, needs funes)
```sh
F=~/.hermes/skills/memory-kit/scripts/funes.sh
$F index                              # always first: incremental, seconds
$F recall "what did we pick for the app subtitle" -k 8
$F get <session> --from N --to M      # copy the `→ get …` line under a hit
```
Finds rephrased content keyword search misses. Hits are verbatim with timestamps; prefer the newest.
Skip hits from subagent sessions when deciding what is current: they are interim reports.

### Keyword / exact search (always available)
```sh
R="python3 -I ~/.hermes/skills/memory-kit/scripts/recall.py"
$R search "invoice template" [--role user] [--since 2027-01-01] [--until ...] [--include-cron] [--limit 20]
$R show h:2060 [--context 3] [--tools]    # messages around a hit
$R sessions --since 2027-01-10             # conversations with their first user line
$R sql "SELECT ..."                        # read-only (SELECT / WITH only)
```
- Terms are ANDed, `"quoted phrase"` stays together, newest first. Terms of 3+ characters use the FTS5 trigram
  index; shorter ones (2-character CJK words) fall back to LIKE.
- Search the user's own words with `--role user` first, then `show` the hit for your reply.

## Rules
- The log holds private conversations. Quote only what the task needs; never copy `state.db`, the funes index
  or bulk dumps into the workspace or anything synced or published.
- Never write to `state.db`. `recall.py` opens it read-only.
- Don't claim "never discussed" from one weak search: try funes, synonyms and `--role any`.
