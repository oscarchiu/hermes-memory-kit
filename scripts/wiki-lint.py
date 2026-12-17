#!/usr/bin/env python3
"""Nightly wiki check, no model needed.

Usage: python3 wiki-lint.py [PATH | --wiki PATH] [--all]
  Prints nothing when everything passes (--all prints a one-line OK). Always exits 0, so a nightly job
  can append the output to its report.

The wiki defaults to $MEMKIT_WORKSPACE/wiki (from ~/.hermes/memory-kit.env), else ./wiki.
Optional settings in wiki/.lint.json (see templates/wiki/.lint.json):
  statuses         allowed frontmatter `status` values
  active_statuses  statuses that go stale after `active_days` (others after `other_days`)
  max_chars        page body limit before you should split it into subpages
  due_words        words that mark an expiry date, e.g. "due 2027-03-01"
  stale            [[regex, why, ignore-if-line-matches-or-null], ...] for moved/renamed things

Checks:
  1. frontmatter missing or malformed (status, updated required)
  2. not updated for too long
  3. page too long (log pages excluded)
  4. [[links]] to missing pages, or to an alias (Obsidian resolves links by file name only)
  5. pages not reachable from index.md
  6. stale wording (the `stale` list)
  7. expiry dates within 30 days or past
  8. duplicate page names or aliases
  9. this month's log/YYYY-MM.md missing
"""
import datetime as dt
import json
import os
import re
import sys

DEFAULTS: dict = {
    "statuses": ["active", "running", "maintained", "planned", "paused", "blocked", "done", "reference"],
    "active_statuses": ["active", "running", "maintained"],
    "active_days": 30,
    "other_days": 90,
    "max_chars": 8000,
    "due_words": ["due", "expires", "到期"],
    "stale": [],
}
FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)
LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
CODE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
ATTACH_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf"}


def kit_env():
    env = {}
    path = os.path.join(os.environ.get("HERMES_HOME", os.path.expanduser("~/.hermes")), "memory-kit.env")
    if os.path.isfile(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = os.path.expandvars(v.strip().strip("'\""))
    return env


def wiki_dir(argv):
    if "--wiki" in argv:
        return os.path.abspath(argv[argv.index("--wiki") + 1])
    paths = [a for a in argv if not a.startswith("-")]
    if paths:  # `wiki-lint.py path/to/wiki` works too
        return os.path.abspath(paths[0])
    ws = os.environ.get("MEMKIT_WORKSPACE") or kit_env().get("MEMKIT_WORKSPACE")
    return os.path.join(ws, "wiki") if ws else os.path.abspath("wiki")


def links(body):
    return LINK_RE.finditer(CODE_RE.sub("", body))


def parse_fm(text):
    m = FM_RE.match(text)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            v = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        fm[k.strip()] = v
    return fm, text[m.end():]


def main():
    argv = sys.argv[1:]
    wiki = wiki_dir(argv)
    if not os.path.isdir(wiki):
        print(f"wiki check: no wiki folder at {wiki}")
        return
    cfg: dict = dict(DEFAULTS)
    cfg_path = os.path.join(wiki, ".lint.json")
    if os.path.isfile(cfg_path):
        cfg.update(json.load(open(cfg_path, encoding="utf-8")))
    today = dt.date.today()
    active = set(cfg["active_statuses"])
    statuses = set(cfg["statuses"]) | active
    due_re = re.compile(r"(?:%s):? ?(\d{4}-\d{2}-\d{2})" % "|".join(map(re.escape, cfg["due_words"])))

    pages = {}  # rel path -> (fm, body)
    for root, _, files in os.walk(wiki):
        for f in files:
            if f.endswith(".md"):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8") as fh:
                    pages[os.path.relpath(p, wiki)] = parse_fm(fh.read())

    def is_meta(rel):
        return rel in ("README.md", "index.md", "log.md") or rel.startswith("log" + os.sep)

    issues = []
    names, stems = {}, set()
    for rel, (fm, _) in pages.items():
        stem = os.path.splitext(os.path.basename(rel))[0]
        stems.add(stem)
        names.setdefault(stem, []).append(rel)
        aliases = (fm or {}).get("aliases") or []
        for a in aliases if isinstance(aliases, list) else [aliases]:
            names.setdefault(a, []).append(rel)
    for n, rels in sorted(names.items()):
        if len(set(rels)) > 1:
            issues.append(f"duplicate name \"{n}\": {', '.join(sorted(set(rels)))}")

    out_links = {}
    for rel, (fm, body) in sorted(pages.items()):
        title = os.path.splitext(rel)[0]
        if not is_meta(rel):
            if fm is None:
                issues.append(f"{title}: missing frontmatter (status / updated)")
            else:
                st, up = fm.get("status"), fm.get("updated")
                if st not in statuses:
                    issues.append(f"{title}: status \"{st}\" is not in the allowed list")
                try:
                    days = (today - dt.date.fromisoformat(up or "")).days
                    limit = cfg["active_days"] if st in active else cfg["other_days"]
                    if days > limit:
                        issues.append(f"{title}: not updated for {days} days ({up}, {st})")
                except ValueError:
                    issues.append(f"{title}: updated \"{up}\" is not a date")
            if len(body) > cfg["max_chars"]:
                issues.append(f"{title}: {len(body):,} chars, over {cfg['max_chars']:,}; split it into subpages")
        for m in links(body):
            target = m.group(1).strip().removesuffix(".md")
            if os.path.splitext(target)[1].lower() in ATTACH_EXT:
                if not os.path.isfile(os.path.join(wiki, "attachments", os.path.basename(target))):
                    issues.append(f"{title}: attachment {target} is not in wiki/attachments/")
                continue
            key = os.path.basename(target)
            if key not in names:
                issues.append(f"{title}: link [[{m.group(1)}]] has no page")
            elif key not in stems:
                real = os.path.splitext(os.path.basename(names[key][0]))[0]
                issues.append(f"{title}: link [[{m.group(1)}]] is an alias; Obsidian won't resolve it, "
                              f"use [[{real}|{key}]]")
            out_links.setdefault(rel, set()).update(names.get(key, []))
        if not is_meta(rel):
            for line in body.splitlines():
                for pat, why, ok in cfg["stale"]:
                    if re.search(pat, line) and not (ok and re.search(ok, line)):
                        issues.append(f"{title}: possibly stale ({why}): {line.strip()[:60]}")
        for m in due_re.finditer(body):
            try:
                left = (dt.date.fromisoformat(m.group(1)) - today).days
            except ValueError:
                continue
            if left < 0:
                issues.append(f"{title}: \"{m.group(0)}\" expired {-left} days ago")
            elif left <= 30:
                issues.append(f"{title}: \"{m.group(0)}\" in {left} days")

    reach, todo = set(), ["index.md"]
    while todo:
        cur = todo.pop()
        if cur not in reach:
            reach.add(cur)
            todo.extend(out_links.get(cur, ()))
    for rel in sorted(pages):
        if not is_meta(rel) and rel not in reach:
            issues.append(f"{os.path.splitext(rel)[0]}: not reachable from index.md")

    month = today.strftime("%Y-%m")
    if os.path.join("log", f"{month}.md") not in pages:
        issues.append(f"log/{month}.md is missing (no change log this month yet)")

    if issues:
        print(f"wiki check found {len(issues)} issue(s):")
        for i in issues:
            print(f"- {i}")
    elif "--all" in argv:
        print(f"wiki check passed ({len(pages)} pages)")


if __name__ == "__main__":
    main()
