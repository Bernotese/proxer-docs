"""Writes the generated tables of the reference pages from the source code of Proxer.

    <proxer>/backend/.venv/bin/python scripts/reference/generate.py --source <proxer> [--check]

A generated table stands between two comments in a page:

    {/* generated: NAME */}
    ...
    {/* end generated */}

Everything around them is written by hand. ``--check`` writes nothing and ends with 1 when a page is out of date.
See README.md in this folder.
"""
from __future__ import annotations

import argparse
import inspect
import os
import re
import sys
import tempfile
import types
import typing
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGES = HERE.parent.parent / "src/content/docs/reference"
BLOCK = re.compile(r"(\{/\* generated: ([\w:.-]+) \*/\}\n).*?(\{/\* end generated \*/\})", re.S)

# Fields of proxer.yaml in the order of the web UI; each group is one table of settings.mdx.
SETTINGS = {
    "proxmox": ["proxmox_endpoint", "proxmox_insecure"],
    "defaults": ["default_node", "default_storage", "default_bridge", "default_image", "default_layout",
                 "default_ssh_keys"],
    "ai": ["ai"],
    "runs": ["parallel_machines", "parallel_runs", "replace_backup", "replace_backup_max_age_hours",
             "proxmox_backup_jobs"],
    "proxer": ["public_url", "acme_email", "log_level"],
    "git": ["git_remote"],
    "hub": ["hub"],
    "resources": ["proxer_storage", "storage_mount", "proxmox_pool", "template_vmid_min", "template_vmid_max",
                  "templates"],
    "checks": ["drift_interval_min", "updates_interval_hours", "service_check_interval_min", "sizing_interval_min", "release_check_hours"],
    "notifications": ["notifications", "summary", "alerts"],
    "backups": ["own_backup"],
}
OLD_FIELDS = {"Alerts": {"discord_webhook_secret", "mention"}}
errors: list[str] = []


def cell(text: str) -> str:
    """Text for a table: a pipe splits a cell, and < or { outside of code is markup in MDX."""
    parts = re.split(r"(`[^`]*`)", " ".join(str(text).split()))
    for i, part in enumerate(parts):
        if not part.startswith("`"):
            parts[i] = part.replace("<", "&lt;").replace("{", "&#123;").replace("}", "&#125;")
    return "".join(parts).replace("|", "\\|")


def table(head: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows])


# --- fields of a model -----------------------------------------------------------------------------------
NAMES = {str: "text", int: "number", bool: "boolean", float: "number", dict: "map", list: "list"}


def limits(meta: typing.Iterable) -> str:
    low = next((m.ge for m in meta if getattr(m, "ge", None) is not None), None)
    high = next((m.le for m in meta if getattr(m, "le", None) is not None), None)
    if low is not None and high is not None:
        return f"{low} to {high}"
    return f"from {low}" if low is not None else ""


def type_text(t: typing.Any, meta: typing.Iterable = ()) -> str:
    from pydantic import BaseModel

    if typing.get_origin(t) is typing.Annotated:
        return type_text(t.__origin__, (*t.__metadata__, *meta))
    origin, args = typing.get_origin(t), typing.get_args(t)
    if origin in (typing.Union, types.UnionType):
        real = [a for a in args if a is not type(None)]
        return " or ".join(dict.fromkeys(type_text(a, meta) for a in real))
    if origin is typing.Literal:
        return ", ".join(f"`{a}`" for a in args) if len(args) < 10 else "text"
    if origin is list:
        inner = args[0] if args else str
        if typing.get_origin(inner) is typing.Annotated:
            inner = inner.__origin__
        if typing.get_origin(inner) is typing.Literal:
            return "list" if len(typing.get_args(inner)) > 6 else "list of " + type_text(inner)
        return {"text": "list of texts", "number": "list of numbers"}.get(type_text(inner), "list")
    if origin is dict:
        return "map"
    if inspect.isclass(t) and issubclass(t, BaseModel):
        return "map"
    name = NAMES.get(t, "any")
    bounds = limits(meta) if t is int else ""
    return f"{name}, {bounds}" if bounds else name


def default_text(f: typing.Any) -> str:
    from pydantic import BaseModel

    if f.is_required():
        return "**required**"
    v = f.get_default(call_default_factory=True)
    if v is None or v == "" or v == [] or v == {}:
        return "empty"
    if isinstance(v, bool):
        return f"`{str(v).lower()}`"
    if isinstance(v, BaseModel):
        return "see text"
    if isinstance(v, list):
        if len(v) > 3 or not all(isinstance(x, str | int) for x in v):
            return "see text"
        if any(str(x).startswith("http") for x in v):
            return "the official hub"
        return ", ".join(f"`{x}`" for x in v)
    return f"`{v}`"


def fields(model: str, only: list[str] | None = None, first: str = "Field") -> str:
    cls, words = MODELS[model], TEXTS.get(model, {})
    skip = OLD_FIELDS.get(model, set())
    own = [k for k in cls.model_fields if k not in skip]
    if model in ("CloudflareConfig", "UnifiConfig"):  # the fields of DnsConfig are in a table of their own
        own = [k for k in own if k not in MODELS["DnsConfig"].model_fields]
    for k in own:
        if k not in words:
            errors.append(f"fields.yaml: {model}.{k} has no text")
    for k in words:
        if k not in cls.model_fields:
            errors.append(f"fields.yaml: {model}.{k} is no field of Proxer any more")
    if model.endswith("Channel") and "type" in own:
        own.remove("type")
    USED.add(model)
    names = only or own
    rows = [[f"`{k}`", type_text(cls.model_fields[k].annotation, cls.model_fields[k].metadata),
             default_text(cls.model_fields[k]), words.get(k, "")] for k in names]
    return table([first, "Type", "Default", "Meaning"], rows)


# --- API ---------------------------------------------------------------------------------------------------
METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH")
PERSON = ("/api/own-config",)


def needs(main: typing.Any, method: str, path: str) -> str:
    """The least a request needs, asked of the function that guards the routes."""
    real = re.sub(r"\{[^}]+\}", "x", path)
    if real in main.PUBLIC_API:
        return "nothing"
    if real.startswith(main.HOOKS):
        return "trigger token"
    if path.startswith(PERSON) or path == "/api/update/start":
        return "admin, no token"
    if re.fullmatch(r"/api/deletions/x/(approve|reject)", real):
        return "a person"
    if main._admin_only(method, real):
        return "`admin`"
    if real == main.MCP_PATH:
        return "any"
    if real.startswith(main.SECRET_PATHS):
        return "environment"
    for scope in ("read", "write"):
        if main._scope_allows(scope, method, real):
            return f"`{scope}`"
    return "`admin`"


def api(area: str) -> str:
    import proxer.main as main

    return table(["Method", "Path", "Needs", "What it does"],
                 [[r.split(" ", 1)[0], f"`{r.split(' ', 1)[1].replace(':path', '')}`", needs(main, *r.split(" ", 1)), text]
                  for r, text in ROUTES[area].items()])


def check_routes() -> None:
    import proxer.main as main
    from fastapi.routing import APIRoute

    real = {f"{m} {r.path}" for r in main.app.routes if isinstance(r, APIRoute) and r.path.startswith("/api/")
            for m in r.methods if m in METHODS}
    known = [r for area in ROUTES.values() for r in area]
    for r in sorted(real - set(known)):
        errors.append(f"routes.yaml: {r} is missing")
    for r in sorted(set(known) - real):
        errors.append(f"routes.yaml: {r} is no route of Proxer any more")
    for r in sorted({r for r in known if known.count(r) > 1}):
        errors.append(f"routes.yaml: {r} is there twice")


# --- CLI ---------------------------------------------------------------------------------------------------
def parsers() -> dict[str, argparse.ArgumentParser]:
    """Every command of `proxer` with its parser, read from the parser cli.main() builds."""
    import proxer.cli as cli

    class Stop(Exception):
        pass

    found: list[argparse.ArgumentParser] = []

    def catch(self: argparse.ArgumentParser, *_: object, **__: object) -> None:
        found.append(self)
        raise Stop

    old = argparse.ArgumentParser.parse_args, sys.argv
    argparse.ArgumentParser.parse_args, sys.argv = catch, ["proxer"]
    try:
        cli.main()
    except Stop:
        pass
    finally:
        argparse.ArgumentParser.parse_args, sys.argv = old
    out: dict[str, argparse.ArgumentParser] = {}

    def walk(p: argparse.ArgumentParser, name: str) -> None:
        subs = [a for a in p._actions if isinstance(a, argparse._SubParsersAction)]
        if name:
            out[name] = p
        for a in subs:
            for k, sub in a.choices.items():
                walk(sub, f"{name} {k}".strip())

    walk(found[0], "")
    return out


def cli_options(command: str) -> str:
    words = OPTIONS.get(command, {})
    rows = []
    for a in CLI[command]._actions:
        if isinstance(a, argparse._HelpAction | argparse._SubParsersAction):
            continue
        name = ", ".join(a.option_strings) if a.option_strings else a.dest.upper()
        value = ""
        if a.choices:
            value = " " + "\\|".join(map(str, a.choices))
        elif a.option_strings and a.nargs != 0:
            value = " " + str(a.metavar or a.dest.upper())
        label = f"`{name}{value.replace(chr(92), '')}`"
        text = words.get(name.split(", ")[-1])
        if text is None:
            errors.append(f"cli.yaml: `{command}` has no text for {name}")
        rows.append([label, text or ""])
    for w in words:
        if not any(w in r[0] for r in rows):
            errors.append(f"cli.yaml: `{command}` has no option {w} any more")
    SEEN.add(command)
    return table(["Argument", "Meaning"], rows)


# --- the rest ----------------------------------------------------------------------------------------------
def events() -> str:
    from proxer.models import NOTIFY_EVENTS

    for k in NOTIFY_EVENTS.keys() ^ EVENTS.keys():
        errors.append(f"events.yaml: {k} is new, or gone from Proxer")
    return table(["Event", "Shown as", "On by default", "Sent when", "`data`"],
                 [[f"`{k}`", e.label, "yes" if e.default else "no", *EVENTS.get(k, ["", ""])]
                  for k, e in NOTIFY_EVENTS.items()])


def providers() -> str:
    from proxer.integrations import provider_types

    types_ = provider_types()
    for k in types_.keys() ^ PROVIDERS.keys():
        errors.append(f"providers.yaml: {k} is new, or gone from Proxer")
    return table(["Type", "Product", "Capabilities", "Version", "Login"],
                 [[f"`{k}`", p.label, ", ".join(f"`{c}`" for c in sorted(p.capabilities)), *PROVIDERS.get(k, ["", ""])]
                  for k, p in types_.items()])


def actions() -> str:
    import json

    groups = json.loads((SOURCE / "frontend/src/jobActions.json").read_text())
    from proxer import models, pipelines

    def works_on(action: str) -> str:
        on = ["`hosts`"] if action in pipelines.SCOPED or action == "dns-machines" else []
        if action in models.INTEGRATION_ACTIONS:
            on.append("connection")
        return " and ".join(on + {"image-build": ["image"], "certificate": ["certificate"]}.get(action, []))

    known = {a["id"] for g in groups for a in g["actions"]}
    for a in set(typing.get_args(models.JobDefAction)) ^ known:
        errors.append(f"jobActions.json and models.JobDefAction differ: {a}")
    from proxer.jobs import Action

    single = set(typing.get_args(Action))
    rows = []
    for g in groups:
        for a in g["actions"]:
            rows.append([f"`{a['id']}`", a["label"], g["group"], works_on(a["id"]),
                         "yes" if a["id"] in single else "no"])
    return table(["Action", "Shown as", "Group", "Works on", "Also a single run"], rows)


def build(name: str) -> str:
    kind, _, what = name.partition(":")
    if kind == "fields":
        return fields(what)
    if kind == "options":
        return fields(what, first="Option")
    if kind == "settings":
        return fields("Settings", SETTINGS[what], first="Key")
    if kind == "api":
        AREAS.add(what)
        return api(what)
    if kind == "cli":
        return cli_options(what.replace(".", " "))
    return {"events": events, "providers": providers, "actions": actions}[kind]()


def main() -> int:
    global SOURCE, MODELS, TEXTS, ROUTES, CLI, OPTIONS, EVENTS, PROVIDERS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--source", required=True, type=Path, help="a checkout of Proxer")
    ap.add_argument("--check", action="store_true", help="write nothing, end with 1 when a page is out of date")
    args = ap.parse_args()
    SOURCE = args.source.resolve()
    scratch = tempfile.mkdtemp(prefix="proxer-reference-")  # importing Proxer makes a workspace
    os.environ.update(PROXER_WORKSPACE=f"{scratch}/workspace", PROXER_CONFIG_DIR=f"{scratch}/config")
    sys.path.insert(0, str(SOURCE / "backend"))

    import yaml
    from proxer import integrations, models
    from proxer.integrations import cloudflare, dns, nas, pbs, proxy, unifi

    MODELS = {n: c for m in (models, integrations, dns, proxy, nas, pbs, cloudflare, unifi)
              for n, c in vars(m).items() if inspect.isclass(c) and hasattr(c, "model_fields")}
    TEXTS, ROUTES, OPTIONS, EVENTS, PROVIDERS = (
        yaml.safe_load((HERE / f"{f}.yaml").read_text()) for f in ("fields", "routes", "cli", "events", "providers"))
    CLI = parsers()
    check_routes()
    for m in models.OPTION_MODELS.values():
        if m.__name__ not in TEXTS:
            errors.append(f"fields.yaml: {m.__name__} is missing")

    changed = []
    for page in sorted(PAGES.glob("*.mdx")):
        old = page.read_text()
        new = BLOCK.sub(lambda m: f"{m[1]}\n{build(m[2])}\n\n{m[3]}", old)
        if new != old:
            changed.append(page.name)
            if not args.check:
                page.write_text(new)
    for key, have in (("fields.yaml", set(TEXTS) - USED - INLINE), ("routes.yaml", set(ROUTES) - AREAS),
                      ("cli.yaml", set(CLI) - SEEN - GROUPS - NO_ARGUMENTS)):
        if have:
            print(f"note: {key}: on no page: {', '.join(sorted(have))}")
    print("\n".join(errors) or "every field, route, command and event has a text")
    print(f"{'out of date' if args.check else 'written'}: {', '.join(changed) or 'nothing'}")
    return 1 if errors or (args.check and changed) else 0


USED: set[str] = set()
AREAS: set[str] = set()
SEEN: set[str] = set()
INLINE = {"Disk", "Stage", "Triggers", "ChannelBase"}  # told in the row of the field that holds them
NO_ARGUMENTS = {"version", "doctor", "plan", "drift", "app list", "cert list", "hub refresh", "token list", "user list",
                "acme-hook"}  # commands without a table
GROUPS = {"user", "token", "app", "image", "dns", "proxy", "nas", "pbs", "cert", "hub"}  # commands with subcommands only

if __name__ == "__main__":
    sys.exit(main())
