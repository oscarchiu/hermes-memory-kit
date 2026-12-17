# Wiki rules

The agent writes this wiki; you read it (Obsidian works well, any Markdown viewer does). It is the one home
for the **current state** of projects, settings and decisions. Ask the agent to change things rather than
editing by hand, so the change log stays complete.

## Who writes, when
- When a project, setting or decision changes, the agent updates the page **in the same turn**: rewrite the
  State section, set frontmatter `updated` to today, append one line to `log/YYYY-MM.md`.
- To find something, the agent reads `index.md` first, then searches the wiki, then the raw conversation log.

## What never goes in
- Passwords, tokens, API keys. Write only where they live ("keychain item `x`", "env var `Y`").
- Anything you wouldn't want synced to every device that shows this folder.

## Folders (rename freely, keep index.md in sync)
- `projects/`: one page per project; split long ones into subpages
- `decisions/`: cross-project "why A, not B" (single-project decisions go on the project page)
- `log/`: one change log per month, listed in `log.md`
- `attachments/`: images embedded in pages

## Frontmatter
```
---
status: active
updated: 2027-01-15
aliases: [old name, repo-name]
tags: [project]
---
```
- `status`: one of the values in `.lint.json` (default: active / running / maintained / planned / paused /
  blocked / done / reference).
- `updated`: the last real content change. Adding a link or fixing formatting doesn't count.
- `aliases`: old names, other-language names, repo names. Links must use the file name: `[[file|alias]]`.

## Page layout
1. First line: a one-sentence summary (index.md quotes it).
2. **State**: what is true *now*. Rewrite it when it changes; don't append dated entries. History goes to `log/`.
3. **Links**: URLs with the date they were last confirmed working.
4. **Locations and parameters**: repo, paths, IDs, ports.
5. **Decisions**: date + decision + reason + **basis**: "user" (they decided) / "agent proposed, user agreed" /
   "agent" (decided alone).
6. **To do**: each line tagged with an owner, e.g. [user] [agent].
7. **Related**: links to related pages.

## Writing rules
- **Keep a page under ~8,000 characters.** Move a whole section to a subpage and leave a summary and link.
- **When changing a value, search the whole wiki for the old one** and fix every copy.
- **Expiry dates as `due YYYY-MM-DD`** (domains, certificates, trials). The nightly check warns 30 days ahead.
- Things that moved or were renamed go into the `stale` list in `.lint.json`, so old wording is caught later.

## How this fits with the rest
- **One home per fact.** Current state lives only here. `MEMORY.md` holds one-line pointers ("see wiki/…");
  procedures live in skills; what happened today goes in the daily note `memory/YYYY-MM-DD.md`.
- **Live state beats notes.** For anything checkable (cron jobs, git, versions, config, ports) the agent checks
  the real thing first and fixes this wiki when they differ.
