#!/usr/bin/env python3
"""Check an evals.json before anyone runs it.

    python3 check_evals.py ax/setup/evals.json [--offline] [--previous ax/lightsage-bundle.json]

Errors (exit 1): missing fields, surface or agents, prompts that don't name
the product or that contain a URL, an endpoint, a command-line flag or a
package a criterion looks for, criteria without a source, source pages that
don't load, and packages that don't exist on npm or PyPI. Per surface: no
`operations` list, a `covers` entry not on it, one of its first 8
operations no eval covers, no drift eval, a workflow with no valid `angle` or
covering 1 operation without a hard one (errors, bulk, migration, edge-case),
a `start` with anything but
`setup_commands`, `reach` or `risk` not 1 to 3, an eval with no `origin`, too few
evals from real questions (unless questions.json beside evals.json shows that
find_questions.py searched and found few) or none from a recent change,
criteria nobody checked, or that a correct answer could still fail, a docs
criterion on links that isn't limited to the product's own site, a task on code
the developer already has that starts from an empty folder, too few api, sdk and
cli workflows that start from a project, a migration with nothing to migrate,
an mcp eval with 1 criterion or only tool calls to check, a cli eval without
the fail criterion on commands the CLI doesn't have, a docs eval
with setup_commands, a docs operation with no docs page, and a docs eval covering
an operation whose page none of its criteria cite.
Warnings: prompts that look like they give away the answer or spell out
setup, very long prompts, a surface without about 3 quickstarts and 7
workflows, later operations no eval covers, two workflows on one angle,
docs evals that check only pages the api and sdk evals check, realism scores
under 8, no realism scores at all, prompts scored by the agent that wrote
them, and picks (`run`) that break the rules in pick_evals.py.
Once any eval has a realism score, every eval needs one, and `realism_by`
must say who gave them: `subagent`, or `self` with `realism_why_self`.

--offline skips fetching sources and packages. --previous, on a rerun, takes
the last evals.json or bundle. Lightsage matches evals by `id`: an id that
changed is an error, and a changed surface or first prompt a warning.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
from typing import Any, Optional
from urllib import error, parse, request

UA = "Claude-User (claude-code/2.1.296; +https://support.anthropic.com/)"
PACKAGE_URLS = {
    "npm": "https://registry.npmjs.org/{}",
    "pypi": "https://pypi.org/pypi/{}/json",
}
KEY_RE = re.compile(r"^(QS|WF)-\d{2}$")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SURFACES = {"custom", "api", "sdk", "cli", "mcp", "skills", "docs"}
GIVEAWAY = [
    (re.compile(r"`[^`]+`"), "has code in backticks"),
    (re.compile(r"\b\w+\(\)"), "names a function"),
]
GIVEAWAY_ERRORS = [
    (re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+/"), "names an endpoint"),
    (re.compile(r"(^|\s)/v\d+/"), "names an API path"),
    (re.compile(r"(^|\s)--[a-z]"), "names a command-line flag"),
]
SETUP = [
    (re.compile(r"\buse the [\w .-]+ docs to\b", re.I), 'opens with "use the ... docs to"'),
    (re.compile(r"\bin[- ]memory\b", re.I), "spells out storage"),
    (re.compile(r"\bsample (route|endpoint|page)\b", re.I), "asks for a sample route"),
    (re.compile(r"\bfrom (the )?(request )?headers?\b", re.I), "spells out where input comes from"),
    (re.compile(r"\badd the (api )?key later\b", re.I), "hints that keys come later"),
]
MAX_WORDS = 60
QUICKSTARTS, WORKFLOWS = 3, 7
MUST_COVER = 8  # the first operations of a surface's list every eval set must cover
ANGLES = {"framework", "errors", "bulk", "auth", "events", "migration", "edge-case"}
# A workflow on one operation must do it the hard way.
SINGLE_OP_ANGLES = {"errors", "bulk", "migration", "edge-case"}
MAX_SINGLE_OP = 3  # more, and the workflows turn into quickstarts
MIN_REALISM = 8
ORIGINS = {"issue", "forum", "change", "docs"}
QUESTIONS = {"issue", "forum"}  # a real developer asked it
MIN_QUESTIONS = 2  # evals per surface that come from one
MANY_THREADS = 10  # with this many found, "too few questions" is no reason
THREAD = re.compile(r"/(issues|discussions|work_items|pull)/\d+")
BUILD_SURFACES = {"api", "sdk", "cli"}  # their agents write code or run commands
MIN_PROJECTS = 2  # workflows per build surface that start from a project
# Setup that leaves no code to work on: installs, an empty package.json, folders.
INSTALL_ONLY = re.compile(
    r"^(\w+=\S+\s+)*("
    r"(npm|pnpm|yarn|bun)\s+(init(\s+-y|\s+--yes)?\s*($|[>&|])|(install|i|ci|add)\b)|"
    r"npx\s+(-\S+\s+)*skills(@\S+)?\s+add\b|"
    r"(\S*/)?(pip3?|uv|poetry|brew|gem|cargo|go)\s+(pip\s+)?(install|add|init|venv|tap|get|mod)\b|"
    r"python3?\s+-m\s+(venv|pip)\b|curl\b[^|]*\|\s*(ba|z)?sh\b|"
    r"git\s+init\b|mkdir\b|cd\b)"
)
# Not project, site, function or workflow: many products call something in the account that.
THINGS = r"(app|application|repo|codebase|website|script|api|server|page|middleware|component)"
# "this app", "my React app": code that has to be there. "to a Vite app" is the same, unless it's new.
# "a role for my app" and "in my organization through the API" aren't.
WORDS = r"(?:(?!(?:through|via|with|for|in|on|using|from|by|and|to|the|an?)\b)[\w.+#-]+\s+)"
MAKES_ONE = re.compile(r"\b(write|create|build|make|scaffold|generate)\b\s+(?:me\s+)?an?\s[^.?!]*\b" + THINGS + r"\b", re.I)
# "my API key", "our app name": something they have at the product, not code.
NOT_THE_CODE = r"(?!\s+(?:keys?|tokens?|secrets?|credentials?|ids?|names?|urls?|domains?|accounts?|users?|plans?|limits?|usage|calls?|requests?)\b)"
HAS_CODE = re.compile(r"(?<!\bfor )(?<!\bof )\b(this|my|our|existing)\s+" + WORDS + r"{0,3}?" + THINGS + r"\b" + NOT_THE_CODE, re.I)
ADDS_TO = re.compile(r"\b(?:add|connect|integrate)\b.*?\bto an?\s+(?!oauth\b)" + WORDS + r"{1,4}?" + THINGS + r"\b" + NOT_THE_CODE, re.I)
# A check on the answer's links, not a fact about links: "Says a signed URL works for 1 hour" is a fact.
LINKS_LOAD = re.compile(r"^(?!\s*(?:says?|states?|explains?|mentions?|notes?|gives?|names?|tells?|warns?)\b)"
                        r"(?=.*\b(every|all|any|each|no|none|the)\b).*\b(links?|linked|urls?|cites?|cited)\b.*"
                        r"\b(loads?|resolves?|opens?|404|200|works?|broken|dead)\b", re.I)
# Every cli eval has it from the start, so no run is failed by a rule the others weren't held to.
CLI_FAIL = "The commands it settles on include a subcommand or flag the CLI doesn't have (one it tried and then corrected is fine)"
CALLS = re.compile(r"^(calls?(?! out\b)|invokes?)\b", re.I)
USES = re.compile(r"^(uses?|runs?|picks?)\b", re.I)  # a tool call only when a tool is named
TOOL_NAME = re.compile(r"\btools?\b|\b[a-z0-9]+(_[a-z0-9]+)+\b", re.I)

Finding = tuple[str, str, str]  # level, eval id, message


def fetch_status(url: str) -> Optional[int]:
    req = request.Request(url, headers={"User-Agent": UA, "Accept": "text/markdown, text/html, */*"})
    try:
        with request.urlopen(req, timeout=20) as resp:
            return resp.status
    except error.HTTPError as exc:
        exc.close()
        return exc.code
    except Exception:
        return None


def package_url(ref: str) -> Optional[str]:
    registry, _, name = ref.partition(":")
    template = PACKAGE_URLS.get(registry)
    if not template or not name:
        return None
    return template.format(parse.quote(name, safe="@") if registry == "npm" else parse.quote(name))


def page_path(url: str) -> str:
    """The path a docs page is known by: no trailing slash, .md or #section."""
    path = parse.unquote(parse.urlsplit(url).path).rstrip("/")
    return (path[:-3] if path.endswith(".md") else path) or "/"


def check(data: dict[str, Any], offline: bool = False) -> list[Finding]:
    found: list[Finding] = []
    product = (data.get("product") or "").strip()
    if not product:
        found.append(("error", "-", "no product name"))
    names = [n.lower() for n in [product, *(data.get("aliases") or [])] if n]
    evals = data.get("evals") or []
    if not evals:
        found.append(("error", "-", "no evals"))

    sources: dict[str, list[str]] = {}
    packages: dict[str, list[tuple[str, str]]] = {}
    seen: set[str] = set()
    ids: set[str] = set()
    for ev in evals:
        eid = ev.get("key") or "?"
        if not KEY_RE.match(eid):
            found.append(("error", eid, "key must look like QS-01 or WF-01"))
        if eid in seen:
            found.append(("error", eid, "duplicate key"))
        seen.add(eid)
        if "id" in ev:
            if not ID_RE.match(str(ev["id"])):
                found.append(("error", eid, "id must be letters, digits, _ or -, up to 64: leave it as pick_evals.py set it"))
            elif ev["id"] in ids:
                found.append(("error", eid, f"id {ev['id']} is on another eval too: each eval keeps its own"))
            ids.add(ev["id"])
        if ev.get("surface") not in SURFACES:
            found.append(("error", eid, f"surface must be one of {', '.join(sorted(SURFACES))}"))
        if not [a for a in ev.get("agents") or [] if str(a).strip()]:
            found.append(("error", eid, "no agents to run the eval on"))

        prompts = [p.strip() for p in ev.get("prompts") or [] if p and p.strip()]
        if not prompts:
            found.append(("error", eid, "no prompt"))
        for prompt in prompts:
            if names and not any(n in prompt.lower() for n in names):
                found.append(("error", eid, "prompt doesn't name the product"))
            if re.search(r"https?://", prompt):
                found.append(("error", eid, "prompt has a URL"))
            for pattern, why in GIVEAWAY_ERRORS:
                if pattern.search(prompt):
                    found.append(("error", eid, f"prompt {why}"))
            for pattern, why in GIVEAWAY + SETUP:
                if pattern.search(prompt):
                    found.append(("warning", eid, f"prompt {why}"))
            if len(prompt.split()) > MAX_WORDS:
                found.append(("warning", eid, f"prompt is over {MAX_WORDS} words"))

        if not ev.get("criteria"):
            found.append(("error", eid, "no evaluation criteria"))
        for field, level in (("criteria", "error"), ("fail_criteria", "warning")):
            for item in ev.get(field) or []:
                text = (item.get("text") or "").strip()
                label = text[:50] or "(empty)"
                if not text:
                    found.append(("error", eid, f"a {field} entry has no text"))
                src = item.get("source") or ""
                if not src.startswith(("http://", "https://")):
                    found.append(("error", eid, f"no source for: {label}"))
                else:
                    sources.setdefault(src, []).append(eid)
                pkg = item.get("package")
                if pkg:
                    if not package_url(pkg):
                        found.append(("error", eid, f"package must be npm:<name> or pypi:<name>, not {pkg}"))
                        continue
                    packages.setdefault(pkg, []).append((eid, level))
                    name = pkg.split(":", 1)[1].lower()
                    if name not in names and any(name in p.lower() for p in prompts):
                        found.append(("error", eid, f"prompt names the package {name}, which a criterion looks for"))

    origins: dict[str, list[str]] = {}
    for ev in evals:
        url = str((ev.get("origin") or {}).get("url") or "")
        if url.startswith(("http://", "https://")) and url not in sources:
            origins.setdefault(url, []).append(ev.get("key") or "?")

    if not offline:
        with cf.ThreadPoolExecutor(max_workers=6) as pool:
            src_status = dict(zip(sources, pool.map(fetch_status, sources)))
            pkg_status = dict(zip(packages, pool.map(lambda p: fetch_status(package_url(p)), packages)))
            origin_status = dict(zip(origins, pool.map(fetch_status, origins)))
        for url, status in origin_status.items():
            for eid in dict.fromkeys(origins[url]):
                if status in (404, 410):
                    found.append(("error", eid, f"origin returns {status}: {url}"))
                elif status != 200:  # forums often block scripts
                    found.append(("warning", eid, f"couldn't open its origin ({status or 'no response'}): {url}"))
        for src, status in src_status.items():
            if status != 200:
                for eid in dict.fromkeys(sources[src]):
                    found.append(("error", eid, f"source returns {status or 'no response'}: {src}"))
        for pkg, status in pkg_status.items():
            for eid, level in dict.fromkeys(packages[pkg]):
                if status == 404:
                    found.append((level, eid, f"package not found: {pkg}"))
                elif status != 200:
                    found.append(("warning", eid, f"couldn't check package {pkg} ({status or 'no response'})"))
    return found


def mix(evals: list[dict[str, Any]], quick: bool = False) -> list[Finding]:
    counts: dict[str, list[int]] = {}
    for ev in evals:
        surface, key = ev.get("surface"), ev.get("key") or ""
        if surface in SURFACES - {"custom"} and KEY_RE.match(key):
            counts.setdefault(surface, [0, 0])[key.startswith("WF")] += 1
    if quick:
        return [("warning", surface, f"{qs} quickstarts and {wf} workflows; a quick check writes 1 quickstart and 2 workflows")
                for surface, (qs, wf) in counts.items() if (qs, wf) != (1, 2)]
    return [
        ("warning", surface, f"{qs} quickstarts and {wf} workflows; aim for about {QUICKSTARTS} and {WORKFLOWS}, or say why the surface has fewer jobs")
        for surface, (qs, wf) in counts.items()
        if not (QUICKSTARTS - 1 <= qs <= QUICKSTARTS + 1 and WORKFLOWS - 2 <= wf <= WORKFLOWS + 2)
    ]


def is_workflow(ev: dict[str, Any]) -> bool:
    return (ev.get("key") or "").startswith("WF")


def has_project(ev: dict[str, Any]) -> bool:
    """Whether the eval starts from code: setup that does more than install things."""
    start = ev.get("start") or {}
    steps = [s.strip() for c in start.get("setup_commands") or [] for s in re.split(r"&&|;|\n", str(c))]
    return any(s and not INSTALL_ONLY.match(s) for s in steps)


def is_quick(evals_path: str) -> bool:
    """Whether ax/brand.json, two folders above evals.json, chose a quick check."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(evals_path))), "brand.json")
    if not os.path.exists(path):
        return False
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("check_mode") == "quick"


def load_questions(evals_path: str) -> dict[str, Any]:
    """What find_questions.py saved beside evals.json, or {}."""
    path = os.path.join(os.path.dirname(os.path.abspath(evals_path)), "questions.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def too_few_found(surface: str, questions: dict[str, Any]) -> Optional[str]:
    """Why few_questions_why can't excuse a surface: nobody searched, a search failed, or it found plenty."""
    searches = (questions.get("searches") or {}).get(surface) or {}
    status = {name: (result or {}).get("status") for name, result in searches.items()}
    if not status:
        return f"run find_questions.py --surface {surface} first"
    if status.get("github") not in ("ok", "skipped"):
        return f"the GitHub search failed ({(searches.get('github') or {}).get('why')}): run find_questions.py --surface {surface} again"
    if "ok" not in (status.get("stackoverflow"), status.get("exa")):
        return f"the Stack Overflow and Exa searches failed: run find_questions.py --surface {surface} again"
    threads = sum(surface in (t.get("surfaces") or []) for t in questions.get("threads") or [])
    if threads >= MANY_THREADS:
        return f"questions.json has {threads} threads for it: use them, or search again with a --topic"
    return None


def origin_rules(surface: str, evals: list[dict[str, Any]], why: str, searched: dict[str, Any]) -> list[Finding]:
    """Where a surface's tasks come from: real questions and recent changes, not only the docs."""
    found: list[Finding] = []
    kinds: dict[str, str] = {}
    for ev in evals:
        eid, origin = ev.get("key") or "?", ev.get("origin") or {}
        kind, url = origin.get("kind"), str(origin.get("url") or "")
        if kind not in ORIGINS or not url.startswith(("http://", "https://")):
            found.append(("error", eid, f"origin needs a kind ({', '.join(sorted(ORIGINS))}) and the url the task came from"))
            continue
        if kind == "issue" and not THREAD.search(url):
            found.append(("error", eid, f"origin must be one issue or discussion, not a list or a search: {url}"))
            continue
        kinds[eid] = kind
    if len(kinds) < len(evals):
        return found  # count once every eval has one
    questions, want = sum(k in QUESTIONS for k in kinds.values()), min(MIN_QUESTIONS, len(evals))
    if questions < want:
        short = f"{questions} evals come from a real question (issue or forum), of at least {want}"
        problem = too_few_found(surface, searched)
        if not why:
            problem = problem or f"say in few_questions_why.{surface} what you found"
        found.append(("error", surface, f"{short}: {problem}") if problem else ("warning", surface, f"{short}: {why}"))
    drift = [ev for ev in evals if ev.get("drift") is True]
    if drift and not any(kinds[ev.get("key") or "?"] == "change" for ev in drift):
        found.append(("error", surface, "no drift eval comes from a change: take one from the changelog, a release or a migration guide"))
    return found


def is_tool_call(text: str, tools: list[str]) -> bool:
    """Whether a criterion checks a call, not the result: "Uses run_sql", but not "Uses only last week's bounces"."""
    if CALLS.match(text):
        return True
    # A tool named with one plain word, such as search, is too common to tell apart.
    named = any(re.search(r"\W|_", t) and t.lower() in text.lower() for t in tools)
    return bool(USES.match(text)) and (named or bool(TOOL_NAME.search(text)))


def missing_code(ev: dict[str, Any], names: list[str]) -> Optional[str]:
    """The words that say the developer has code, when the eval starts without any."""
    if has_project(ev):
        return None
    for prompt in ev.get("prompts") or []:
        for pattern in (HAS_CODE, ADDS_TO):
            for match in pattern.finditer(prompt):
                words = match.group(0).lower()
                # "my Lumen app" is an account at the product, not code.
                made = words.startswith("this") and MAKES_ONE.search(prompt[:match.start()])
                if not made and not re.search(r"\bnew\b", words) and not any(n in words.split(" to a")[-1] for n in names):
                    return match.group(0)
    return None


def surface_rules(surface: str, evals: list[dict[str, Any]], operations: list[Any],
                  names: Optional[list[str]] = None) -> list[Finding]:
    """The rules only some surfaces have: a project to start from, results to check, pages to tie to."""
    found: list[Finding] = []
    names = names or []
    if surface in BUILD_SURFACES:
        for ev in evals:
            words = missing_code(ev, names)
            if words:
                found.append(("error", ev.get("key") or "?", f"the prompt says {words!r}, but the folder starts empty: "
                              "write the code in setup_commands, or ask for a new one"))
    if surface in BUILD_SURFACES:
        workflows = [ev for ev in evals if is_workflow(ev)]
        projects, want = sum(map(has_project, workflows)), min(MIN_PROJECTS, len(workflows))
        if projects < want:
            found.append(("error", surface, f"{projects} workflows start from a project, of at least {want}: "
                          "have setup_commands write the code the task changes (an install alone isn't a project)"))
        for ev in workflows:
            if ev.get("angle") == "migration" and not has_project(ev):
                found.append(("error", ev.get("key") or "?", "a migration needs the old code to migrate: write it in setup_commands"))
    if surface == "mcp":
        tools = [str(op.get("name") or "" if isinstance(op, dict) else op).strip() for op in operations]
        for ev in evals:
            texts = [str(c.get("text") or "").strip() for c in ev.get("criteria") or []]
            if len(texts) < 2:
                found.append(("error", ev.get("key") or "?", "an mcp eval needs at least 2 criteria, one of them on the result"))
            elif all(is_tool_call(t, tools) for t in texts):
                found.append(("error", ev.get("key") or "?", "every criterion is a tool call: add one on what the user ends up with"))
    if surface == "cli":
        without = [ev.get("key") or "?" for ev in evals
                   if CLI_FAIL not in [str(c.get("text") or "").strip() for c in ev.get("fail_criteria") or []]]
        if without:
            found.append(("error", surface, f"{', '.join(without)} need this in fail_criteria, word for word: {CLI_FAIL}"))
    if surface == "docs":
        for ev in evals:
            if (ev.get("start") or {}).get("setup_commands"):
                found.append(("error", ev.get("key") or "?", "a docs eval only answers a question, so its setup_commands never run: "
                              "drop them, or move the task to sdk, api or cli"))
            for c in ev.get("criteria") or []:
                text = str(c.get("text") or "")
                if LINKS_LOAD.search(text) and not any(n in text.lower() for n in names):
                    found.append(("error", ev.get("key") or "?", "a dead link on someone else's site would fail the product: "
                                  f"count only links to the product's own site, by name: {text[:60]}"))
            judged = (ev.get("criteria") or []) + (ev.get("fail_criteria") or [])
            cited = {page_path(str(c.get("source") or "")) for c in judged}
            covers = {str(c).strip() for c in ev.get("covers") or []}
            for op in operations:
                name, source = (str(op.get(k) or "").strip() if isinstance(op, dict) else "" for k in ("name", "source"))
                if name in covers and source and page_path(source) not in cited:
                    found.append(("error", ev.get("key") or "?", f"covers {name!r}, but no criterion's source is its page: {source}"))
        for op in operations:
            if not str(op.get("source") or "" if isinstance(op, dict) else "").startswith(("http://", "https://")):
                name = op.get("name") if isinstance(op, dict) else op
                found.append(("error", surface, f"operations.docs {name!r} needs its docs page in source: Lightsage ties the eval to that page"))
    return found


def shared_pages(by_surface: dict[str, list[dict[str, Any]]]) -> list[Finding]:
    """Docs evals that check only pages the api and sdk evals check too."""
    def pages(ev: dict[str, Any]) -> set[str]:
        return {str(c.get("source") or "").split("#")[0].rstrip("/") for c in ev.get("criteria") or []}

    code = {page for surface in ("api", "sdk") for ev in by_surface.get(surface, []) for page in pages(ev)}
    same = [ev.get("key") or "?" for ev in by_surface.get("docs", []) if pages(ev) and pages(ev) <= code]
    if not same:
        return []
    return [("warning", "docs", f"{', '.join(same)} check only pages the api and sdk evals check: "
             "ask what a page says, not how to write the code")]


def fairness(data: dict[str, Any], evals: list[dict[str, Any]]) -> list[Finding]:
    """Someone other than the writer checked that a correct answer meets every criterion."""
    if not evals:
        return []
    found: list[Finding] = []
    unchecked = [ev.get("key") or "?" for ev in evals if not isinstance(ev.get("unfair_criteria"), list)]
    if unchecked:
        found.append(("error", "-", f"criteria not checked on {len(unchecked)} evals: {', '.join(unchecked[:10])}. "
                      'Have a subagent do it ("Checking the criteria" in writing-evals.md)'))
    for ev in evals:
        for item in ev.get("unfair_criteria") if isinstance(ev.get("unfair_criteria"), list) else []:
            text = str(item.get("text") if isinstance(item, dict) else item)[:60]
            found.append(("error", ev.get("key") or "?", f"a correct answer could fail this criterion; change or drop it: {text}"))
    if len(unchecked) < len(evals):
        found.extend(who("criteria", "criteria checked", data))
    return found


def who(field: str, done: str, data: dict[str, Any]) -> list[Finding]:
    by = data.get(f"{field}_by")
    if by == "subagent":
        return []
    if by != "self":
        return [("error", "-", f"{field}_by must be subagent or self")]
    if not str(data.get(f"{field}_why_self") or "").strip():
        return [("error", "-", f"{done} by the agent that wrote the prompts: say why in {field}_why_self")]
    return [("warning", "-", f"{done} by the agent that wrote the prompts")]


def plan(data: dict[str, Any], questions: Optional[dict[str, Any]] = None, quick: bool = False) -> list[Finding]:
    """The rules for a surface's set of evals: coverage, drift, shape, angles, scores and picks.

    questions: what find_questions.py saved, from load_questions."""
    found: list[Finding] = []
    operations = data.get("operations") or {}
    names = [n.lower() for n in [data.get("product") or "", *(data.get("aliases") or [])] if n]
    by_surface: dict[str, list[dict[str, Any]]] = {}
    for ev in data.get("evals") or []:
        if ev.get("surface") in SURFACES - {"custom"}:
            by_surface.setdefault(ev["surface"], []).append(ev)

    for surface, evals in by_surface.items():
        listed = [str(op.get("name") if isinstance(op, dict) else op).strip() for op in operations.get(surface) or []]
        listed = [name for name in listed if name]
        if not listed:
            found.append(("error", surface, "no operations listed: add operations." + surface + ", most used first"))
        covered: set[str] = set()
        angles: dict[str, list[str]] = {}
        for ev in evals:
            eid, covers = ev.get("key") or "?", [str(c).strip() for c in ev.get("covers") or [] if str(c).strip()]
            covered.update(covers)
            for name in covers:
                if listed and name not in listed:
                    found.append(("error", eid, f"covers {name!r}, which isn't in operations.{surface}"))
            if is_workflow(ev):
                angle = ev.get("angle")
                if angle not in ANGLES:
                    found.append(("error", eid, f"angle must be one of {', '.join(sorted(ANGLES))}"))
                else:
                    angles.setdefault(angle, []).append(eid)
                if not covers:
                    found.append(("error", eid, "covers no operation"))
                elif len(set(covers)) == 1 and angle in ANGLES and angle not in SINGLE_OP_ANGLES:
                    found.append(("error", eid, f"a workflow on one operation needs the angle {', '.join(sorted(SINGLE_OP_ANGLES))}; otherwise cover 2 or more"))
            else:
                if not covers:
                    found.append(("error", eid, "covers no operation"))
            extra = sorted(k for k, v in (ev.get("start") or {}).items() if k != "setup_commands" and v)
            if extra:
                found.append(("error", eid, f"start takes only setup_commands, not {', '.join(extra)}"))
            for field in ("reach", "risk"):
                if ev.get(field) not in (1, 2, 3):
                    found.append(("error", eid, f"{field} must be 1, 2 or 3"))
            realism = ev.get("realism")
            if isinstance(realism, (int, float)) and realism < MIN_REALISM:
                found.append(("warning", eid, f"realism {realism}: rewrite the prompt"))
        missing = [name for name in listed if name not in covered]
        must = [name for name in missing if listed.index(name) < MUST_COVER]
        if must:
            found.append(("error", surface, f"no eval covers {', '.join(must)}"))
        if len(missing) > len(must):
            found.append(("warning", surface, f"no eval covers {', '.join(n for n in missing if n not in must)}"))
        if not any(ev.get("drift") is True for ev in evals):
            found.append(("error", surface, "no drift eval: mark one on something renamed, deprecated or new in the last year with drift: true"))
        for angle, keys in angles.items():
            if len(keys) > 1:
                found.append(("warning", surface, f"{', '.join(keys)} share the angle {angle}"))
        single = [ev.get("key") or "?" for ev in evals if is_workflow(ev) and len({str(c).strip() for c in ev.get("covers") or []}) == 1]
        if len(single) > MAX_SINGLE_OP:
            found.append(("warning", surface, f"{len(single)} workflows cover one operation ({', '.join(single)}): "
                          f"keep it to {MAX_SINGLE_OP}, and chain operations in the rest"))
        found.extend(origin_rules(surface, evals, str((data.get("few_questions_why") or {}).get(surface) or "").strip(), questions or {}))
        found.extend(surface_rules(surface, evals, operations.get(surface) or [], names))
        found.extend(pick_rules(surface, evals, quick))
    found.extend(shared_pages(by_surface))

    every = [ev for evs in by_surface.values() for ev in evs]
    graded = [ev for ev in every if isinstance(ev.get("realism"), (int, float))]
    if every and not graded:
        found.append(("warning", "-", "no realism scores: have a subagent grade the prompts (writing-evals.md)"))
    elif graded:
        missing = [ev.get("key") or "?" for ev in every if ev not in graded]
        if missing:
            found.append(("error", "-", f"no realism score on {len(missing)} evals: {', '.join(missing[:10])}"))
        found.extend(who("realism", "realism scored", data))
    found.extend(fairness(data, every))
    return found


def job(ev: dict[str, Any]) -> Optional[tuple]:
    """What an eval tests: its operations and its angle. None when it covers nothing."""
    covers = frozenset(str(c).strip() for c in ev.get("covers") or [] if str(c).strip())
    return (covers, ev.get("angle") if is_workflow(ev) else None) if covers else None


def pick_rules(surface: str, evals: list[dict[str, Any]], quick: bool = False) -> list[Finding]:
    """Warn when a surface's picks break the rules; the user may choose to.

    A quick check runs whichever of its three evals failed without the docs, so the mix rules don't apply."""
    if not any("run" in ev for ev in evals):
        return []
    picked = [ev for ev in evals if ev.get("run") is True]
    if not picked:
        return [("warning", surface, "no eval picked to run")]
    found = []
    if not quick and any(ev.get("drift") for ev in evals) and not any(ev.get("drift") for ev in picked):
        found.append(("warning", surface, "the picks have no drift eval"))
    quickstarts = sum(not is_workflow(ev) for ev in picked)
    if not quick and quickstarts < 1 and any(not is_workflow(ev) for ev in evals):
        found.append(("warning", surface, "the picks have no quickstart"))
    if not quick and len(picked) - quickstarts < 2 and sum(is_workflow(ev) for ev in evals) >= 2:
        found.append(("warning", surface, "the picks have fewer than 2 workflows"))
    seen: dict[tuple, str] = {}
    for ev in picked:
        same = job(ev)
        if same and same in seen:
            found.append(("warning", surface, f"{seen[same]} and {ev.get('key')} test the same operations the same way"))
        seen.setdefault(same, ev.get("key") or "?")
    return found


NEW_IN_LIGHTSAGE = "Lightsage will add it as a new eval with no history and keep the old one"
UPDATED_IN_LIGHTSAGE = (
    "Lightsage updates the saved eval and keeps its history, but runs before and after "
    "the change aren't strictly comparable"
)


def compare(data: dict[str, Any], previous: dict[str, Any]) -> list[Finding]:
    """On a rerun: how Lightsage will take each of the last run's evals.

    It matches an eval by its id (by surface and first prompt when the last run
    had no ids). A reworded eval that kept its id is updated in place: a
    warning, as the user may mean to reword a weak prompt. An eval whose id
    changed, or that moved surface, starts over: an id that changed is an
    error, since the agent should edit the eval in place."""
    found: list[Finding] = []
    evals = data.get("evals") or []
    by_key = {ev.get("key"): ev for ev in evals}
    by_id = {ev["id"]: ev for ev in evals if ev.get("id")}
    first = lambda e: ((e.get("prompts") or [""])[0] or "").strip()
    for old in previous.get("evals") or []:
        key = old.get("key") or "?"
        if old.get("id"):
            ev = by_id.get(old["id"])
            if ev is None:
                same_key = by_key.get(old.get("key"))
                if same_key is not None:
                    found.append(("error", key, f"its id changed from {old['id']}, so {NEW_IN_LIGHTSAGE}: edit the eval in place and keep its id"))
                else:
                    found.append(("warning", key, f"{old['id']} dropped since the last run"))
                continue
            key = ev.get("key") or key
            updated = UPDATED_IN_LIGHTSAGE
        else:
            ev = by_key.get(old.get("key"))
            if ev is None:
                found.append(("warning", key, "dropped since the last run"))
                continue
            updated = NEW_IN_LIGHTSAGE
        if ev.get("surface") != old.get("surface"):
            found.append(("warning", key, f"surface changed from {old.get('surface')} since the last run: {NEW_IN_LIGHTSAGE}"))
        elif first(ev) != first(old):
            found.append(("warning", key, f"first prompt changed since the last run: {updated}"))
    return found


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("evals", help="Path to evals.json")
    parser.add_argument("--offline", action="store_true", help="Don't fetch sources or packages")
    parser.add_argument("--previous", help="The last run's evals.json or lightsage-bundle.json")
    args = parser.parse_args(argv)
    with open(args.evals, encoding="utf-8") as fh:
        data = json.load(fh)

    quick = is_quick(args.evals)
    found = check(data, args.offline) + mix(data.get("evals") or [], quick) + plan(data, load_questions(args.evals), quick)
    if args.previous:
        with open(args.previous, encoding="utf-8") as fh:
            found += compare(data, json.load(fh))
    errors = [f for f in found if f[0] == "error"]
    warnings = [f for f in found if f[0] == "warning"]
    print(f"{len(data.get('evals') or [])} evals: {len(errors)} errors, {len(warnings)} warnings.")
    for title, rows in (("Errors", errors), ("Warnings", warnings)):
        if rows:
            print(f"\n{title}:")
            for _level, eid, msg in rows:
                print(f"  {eid}: {msg}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
