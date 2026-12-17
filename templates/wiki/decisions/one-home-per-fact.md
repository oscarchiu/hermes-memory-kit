---
status: reference
updated: 2000-01-01
aliases: []
tags: [decision]
---
Current state lives only in the wiki; everything else points here.

## State
| Kind of knowledge | Home |
|---|---|
| Current state of projects, settings, decisions | this wiki |
| Facts every session needs | Hermes `MEMORY.md` / `USER.md`, one line + "see wiki/…" |
| Procedures, pitfalls, how-tos | skills |
| What happened today | daily note `memory/YYYY-MM-DD.md` |
| Exact words, dates, numbers from past chats | the raw conversation log (`recall.py`, `funes.sh`) |

## Decisions
- Keep one home per fact. Reason: when the same fact lives in memory, the wiki and a skill, one copy goes
  stale and the agent acts on it. Basis: agent proposed, user agreed.
- Live state beats notes. Reason: cron jobs, git, config and ports can be checked in seconds; notes drift.
  Basis: agent proposed, user agreed.

## Related
- [[README]]
