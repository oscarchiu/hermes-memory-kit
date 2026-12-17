# hermes-memory-kit

[繁體中文](README.zh-TW.md)

A long-term memory system for [Hermes Agent](https://hermes-agent.nousresearch.com/) that stays small, stays
current, and points to where each fact came from. Storage and search are local: no extra API key, no memory
service, no vendor lock-in. The only model it needs is one you already configured in Hermes.

**Who it is for:** people who use one Hermes agent every day for months and want it to remember projects,
decisions and preferences correctly. It asks for some upkeep: the agent writes a wiki, and you read a short
report every morning. If you want memory you install and never look at again, this isn't it.

It is mostly a set of rules, plus about 1,000 lines of scripts that make them hold:

1. **One home per fact.** The current state of projects, settings and decisions lives only in a wiki.
   Memory holds one-line pointers. Procedures live in skills. What happened today goes in a daily note.
2. **Live state beats notes.** Before acting on anything checkable (cron jobs, git, config, ports), the agent
   checks the real thing and fixes the wiki when they differ.
3. **Every memory entry names its source**: a wiki page, a skill, a file, or "(user, date)". The nightly job
   enforces this for new entries; it is a rule the model follows, not a database constraint.
4. **The raw conversation log is never compressed away.** Hermes keeps every message in `~/.hermes/state.db`;
   it is searched at query time when the summaries miss a detail, so trimming memory loses nothing, as long
   as you keep that file (back it up, see [Limits](#limits)).
5. **A nightly job does the housekeeping**: reads the day's notes, updates memory and the wiki, trims, and
   reports every night, even when there was nothing to do.

## How it fits together

```mermaid
flowchart LR
  chat[Conversations] -->|during the day| notes[Daily notes<br/>memory/YYYY-MM-DD.md]
  chat -->|state changes, same turn| wiki[Wiki<br/>current state]
  chat -.->|Hermes keeps| log[(Raw log<br/>state.db)]
  notes -->|nightly curation| mem[MEMORY.md / USER.md<br/>one-line pointers]
  notes -->|nightly reconciliation| wiki
  mem -->|loaded every turn| agent[Agent]
  wiki -->|looked up| agent
  log -->|recall.py / funes| agent
```

Lookup order for the agent: live state → memory → wiki and notes → raw log.

| Piece | What it is | Needs |
|---|---|---|
| `skill/` | Skill `memory-kit`: daytime rules, lookup order, search commands | Hermes |
| `skill/scripts/recall.py` | Read-only keyword search over `~/.hermes/state.db` (SQLite FTS5) | Python 3.9+ |
| `skill/scripts/funes.sh` | Optional semantic search over past chats with [funes](https://github.com/huggingface/funes) | funes + its Hermes converter |
| `scripts/memory-curation.sh` | Pre-script for the nightly cron job: lists new notes, snapshots memory | bash |
| `templates/curation-prompt.md` | The nightly job's instructions (yours to edit) | any capable model |
| `templates/wiki/` | Starter wiki: rules, index, change log, example pages | Markdown (Obsidian-friendly) |
| `scripts/wiki-lint.py` | Model-free wiki check: frontmatter, stale pages, broken links, expiry dates | Python 3.9+ |
| `ask/` | Optional "ask memory" profile: a small zero-tool model answers from your notes with citations | any OpenAI-compatible endpoint (local works) |

## Requirements

- Hermes Agent with cron and the `memory` tool (built and tested on Hermes 1.0.6).
- macOS or Linux, `bash`, Python 3.9+. No Python packages to install.
- A strong model configured in Hermes for the nightly job (see [Choosing the curation model](#choosing-the-curation-model)).
- Optional: [funes](https://github.com/huggingface/funes) for semantic search; an OpenAI-compatible endpoint
  (local is fine) for "ask memory".

## Install

### Let your agent do it

Paste this to your Hermes agent. It installs the kit, asks you three things first, and leaves the steps that
need your approval to you.

```text
Install hermes-memory-kit for yourself: https://github.com/oscarchiu/hermes-memory-kit
Clone it to ~/src/hermes-memory-kit and read README.md and install.sh before changing anything.
Before installing, ask me:
  1. which folder is your workspace (it will hold wiki/ and memory/; suggest one if you don't have one),
  2. which model should run the nightly curation and at what time and time zone,
  3. whether I want the optional parts (funes semantic search, the "ask memory" profile).
Then run ./install.sh --dry-run, show me what it will do, and run it for real.
Add the memory-kit line to your workspace rules file.
Don't create the cron job yourself: print the exact `hermes cron create ...` command for me to run.
Finish with a short list: what you installed, what I still need to do, how to check it works.
```

### By hand

```sh
git clone https://github.com/oscarchiu/hermes-memory-kit.git ~/src/hermes-memory-kit
cd ~/src/hermes-memory-kit
./install.sh --workspace ~/agent-workspace     # --dry-run to preview, --with-ask for the ask profile
```

The workspace is the folder that will hold `wiki/` and `memory/`. Pick it once: the same path goes into the
cron job's `--workdir` below, and both are stored in `~/.hermes/memory-kit.env` as `MEMKIT_WORKSPACE`.
If they differ, the nightly job curates the wrong folder.

The installer creates `~/.hermes/memory-kit.env`, installs the skill and the pre-script, and sets up the
workspace (`wiki/`, `memory/`, `memory-kit/`). It never overwrites your wiki, your settings or your curation
prompt, and it doesn't touch Hermes config or create cron jobs. It prints the next steps:

1. Add one line to your workspace rules file (`.hermes.md` or `AGENTS.md`):
   `Memory: follow skill memory-kit. Write today's notes to memory/YYYY-MM-DD.md; current state lives in wiki/.`
2. Create the nightly job. `--model` takes a model name from your Hermes config; use your strongest
   (see [Choosing the curation model](#choosing-the-curation-model)). `--workdir` must be the workspace above.
   ```sh
   hermes cron create "0 3 * * *" "Read memory-kit/curation-prompt.md in the workspace and do it." \
     --name "Nightly memory curation" --script memory-curation.sh --workdir ~/agent-workspace \
     --model <your-strongest-model> --timezone "Your/Zone" --deliver local
   ```
3. Find the job's id with `hermes cron list`, run it once with `hermes cron run <id>`, and read the report in
   the newest file of `~/.hermes/cron/output/<id>/`. With no daily notes yet it just says there was nothing to do.

**Using a profile other than the default?** Install into that profile and point every command at it:
`HERMES_HOME=~/.hermes/profiles/<name> ./install.sh …`, then `hermes -p <name> cron create …` (and
`-p <name>` on `cron list` / `cron run`). Otherwise the job looks for the script in the wrong place.

To check the wiki by hand: `python3 <workspace>/memory-kit/wiki-lint.py --all` (without `--all` it prints
nothing when everything passes).

Snapshots of `MEMORY.md` / `USER.md` are taken before every curation run
(`~/.hermes/memory-kit/snapshots/`, newest 14 kept). Rolling back is a copy.

### Already have a full MEMORY.md?

Nothing is migrated or rewritten at install time. From the first night on, the curation job applies the rules
to your existing entries a few at a time (at most 8 trimmed per night when memory is over its target): it moves
details to wiki pages first, then shortens the entry to a pointer. Read those reports for the first week.

### Upgrade and uninstall

- **Upgrade:** `git pull`, then run `./install.sh` again. It updates the skill and scripts and keeps your
  settings, wiki and curation prompt. Compare `templates/curation-prompt.md` with your copy if you want new rules.
- **Uninstall:** `hermes cron remove <id>`; delete `~/.hermes/skills/memory-kit`, `~/.hermes/scripts/memory-curation.sh`,
  `~/.hermes/memory-kit.env` and `~/.hermes/memory-kit/` (snapshots); remove the line from your rules file.
  Your wiki, notes and `MEMORY.md` stay as they are.

### Optional: semantic search with funes

[funes](https://github.com/huggingface/funes) (Apache-2.0, by Hugging Face) is a local hybrid search with a
reranker. It finds rephrased content that keyword search misses. The models run on your machine after one download.

1. Install funes (see its README).
2. Clone [funes-integrations](https://github.com/huggingface/funes-integrations) for its Hermes converter.
   This kit doesn't bundle it: that repository has no license file, so we point to your copy instead.
3. In `~/.hermes/memory-kit.env` set
   `MEMKIT_FUNES_CONVERT=<clone>/hermes/plugin/convert.py`.
4. `~/.hermes/skills/memory-kit/scripts/funes.sh index`, then `… recall "your question"`.
   Use `--multilingual` models (the script does this on the first index) if you write in more than one language.

The index holds your private conversations. It lives in `~/.local/share/memory-kit/funes` by default; keep it
out of synced or published folders.

### Optional: the "ask memory" profile

A separate Hermes profile where a small model with **no tools** answers "what did we decide about X" from
your wiki, notes, memory and past chats, citing every claim. A plugin does the searching before each turn,
so the model can't run anything, and instructions hidden in your notes have nothing to act on.

1. `./install.sh --with-ask` (copies `ask.py` to `~/.hermes/memory-kit/`).
2. Set `MEMKIT_ASK_URL` / `MEMKIT_ASK_MODEL` in `~/.hermes/memory-kit.env` (any OpenAI-compatible endpoint; a
   local llama.cpp or Ollama server keeps it free and private). Test: `python3 -I ~/.hermes/memory-kit/ask.py "question"`.
3. Create a profile, give it zero tools and the plugin:
   ```sh
   hermes profile create ask --no-skills --no-alias
   cp ask/SOUL.md ~/.hermes/profiles/ask/SOUL.md
   cp -R ask/plugin ~/.hermes/profiles/ask/plugins/memory-kit-ask
   hermes -p ask plugins enable memory-kit-ask
   ```
4. Turn its tools and memory off. Zero tools is what makes this profile safe, so check it took:
   ```sh
   hermes -p ask config set platform_toolsets.cli '[]'
   hermes -p ask config set memory.memory_enabled false
   hermes -p ask config set memory.user_profile_enabled false
   ```
   Then point the profile's model at your endpoint (`config set` the keys `model.default`, `model.provider`
   and `model.base_url`).
   Add the same `platform_toolsets` line for any other platform you use the profile from.

## Choosing the curation model

The nightly job rewrites the memory that every later session reads, so this is the one place not to save.
A wrong entry made at 3 a.m. gets acted on all the next day.

**What we use:** Claude Opus 5.5, every night since December 2026, on a memory of about 15,000 + 6,000 characters.
We haven't tested smaller models on this job, so we can't name a minimum. Any model you try needs:

- **Reliable tool calls.** It uses the `memory` tool, edits wiki files, and runs shell commands (search, git, `hermes cron list`).
- **Careful instruction following over a long spec.** It must patch old entries instead of appending new ones,
  check live state before writing, and leave out preferences the user never stated.
- **Room in the context window** for the spec, both memory files, the day's notes and the wiki pages it opens.
  That is tens of thousands of tokens on a busy day.
- **Good writing in your language.** Every entry it writes is read on every turn.

**How much it uses:** on our setup a night costs roughly 0.4–1.1 million cached input tokens, 55–95 thousand
uncached input tokens and 5–25 thousand output tokens (December 2026, 8 runs). We run it on a subscription,
so we can't give a dollar figure; price it with your provider's rates for cached and uncached input.

**Privacy:** the kit stores and searches everything on your disk, but the curation model reads your notes,
memory and wiki pages. With a cloud model, that text goes to its provider like any other Hermes conversation.
Use a local model if that is not acceptable.

If you try a smaller or local model, read the reports closely for the first week. The snapshots in
`~/.hermes/memory-kit/snapshots/` let you roll back a bad night. Daytime parts don't need a strong model:
`recall.py`, `wiki-lint.py` and funes use none, and "ask memory" runs fine on a local ~30B model.

## Day-to-day

- The agent writes `memory/YYYY-MM-DD.md` as it works and updates wiki pages in the same turn as a change.
- Every morning you get one curation report: what was added, updated, trimmed or removed, and which wiki
  pages were reconciled.
- When the agent says "I don't remember", ask it to check the log:
  `recall.py search "<words>" --role user` finds what you said, word for word.

## Why not just …

- **…let Hermes memory grow?** It is loaded every turn and has a hard limit. Once it fills up with details,
  nothing new fits, and stale details get acted on.
- **…a vector database for everything?** Summaries drift and can't be corrected in one place. A wiki can, and
  the raw log keeps the original wording for when you need proof.
- **…a hosted memory service?** Some need an OpenAI key for search, or store your history in their cloud. This
  kit stores and indexes everything on your disk; only the model you choose sees the text it works on.

## Limits

- Hermes only for now. The ideas carry over to other agents; the scripts read Hermes's `state.db` and use its cron.
- Curation quality depends on the model, and we have only run it on Claude Opus 5.5 (see above).
- The wiki needs a writer who follows the rules. The nightly reconciliation catches most misses, not all.
- The raw log is only as safe as `~/.hermes/state.db`. Back it up (copy it with `sqlite3 state.db ".backup 'copy.db'"`,
  not a plain file copy while Hermes runs), and don't prune old sessions you may want to search later.

## Credits

The rules grew out of daily use by one person and one agent, starting October 2026.
Semantic search: [funes](https://github.com/huggingface/funes) by Hugging Face.

## License

MIT, see [LICENSE](LICENSE).
