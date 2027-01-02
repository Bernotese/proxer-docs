#!/usr/bin/env python3
"""Writes the generated part of src/content/docs/ai/mcp-tools.mdx from the code of Proxer.

    <proxer>/backend/.venv/bin/python scripts/reference/mcp_tools.py <path to a checkout of proxer>

It imports `proxer.mcp`, `proxer.mcp_guide` and the scope rule of `proxer.main`, so it needs the Python environment
of that checkout (docs/development.md there). Everything between the two marker lines of the page is replaced; the
text around them is written by hand. A tool that has no area below stops the script: give it one.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "src/content/docs/ai/mcp-tools.mdx"
START, END = "{/* generated:start */}", "{/* generated:end */}"

AREAS: list[tuple[str, str]] = [(title, names) for title, names in (
    ("Orientation", "guide whoami proxer_info doctor proxmox_check get_proxmox_connection proxer_update_check "
                    "get_schema list_actions get_needs get_what_runs"),
    ("Machines", "list_vms get_vm status get_vm_status save_vm preview_vm plan_vm copy_vm rename_machine tag_machines "
                 "delete_vm open_changes rollout_preview plan get_drift adopt_drift list_nodes "
                 "list_container_templates"),
    ("Physical hosts", "list_hosts get_host save_host preview_host delete_host get_host_bootstrap check_host "
                       "forget_host_key get_host_analysis analyze_host import_host_apps"),
    ("Import of Proxmox VMs", "import_candidates import_preview import_vms manage_imported_vm list_foreign_guests link_appliance get_login_script"),
    ("The whole lab", "get_dashboard save_dashboard find_dashboard_logos get_energy get_energy_history get_energy_config save_energy_config list_energy_sensors get_map list_states get_documentation get_documentation_folder test_documentation_folder "
                      "set_documentation_folder write_documentation choose_documentation_version "
                      "new_documentation_key forget_documentation_host_keys"),
    ("Images", "list_images image_catalog preview_image save_image delete_image"),
    ("Modules and baseline", "list_modules get_module list_step_types validate_module save_module delete_module "
                             "get_baseline save_baseline get_variables get_usage"),
    ("Hub", "hub_search hub_list hub_refresh hub_updates hub_preview hub_install hub_update hub_remove "
            "hub_install_set hub_app_set_preview hub_install_app_set hub_image_preview hub_add_image "
            "hub_update_image"),
    ("Apps and their templates", "list_apps get_app get_survey make_survey app_offers preview_app save_app forget_app "
                          "list_app_sets get_app_set check_app_set save_app_set delete_app_set list_running_apps "
                          "draft_app_set share_app_set submit_app_set"),
    ("Runs", "start_job get_job get_job_output list_jobs cancel_job rerun_job"),
    ("Deletions that wait for a person", "list_deletions get_deletion"),
    ("Jobs, checks and schedules", "list_job_defs get_job_def save_job_def change_job_step delete_job_def "
                                   "run_job_def preview_hosts list_checks get_summary send_message list_schedules cron_preview"),
    ("Updates, services and space", "get_updates get_vm_updates preview_image_update save_image_update "
                                    "get_vulnerabilities get_service_checks get_space get_sizing set_sizes"),
    ("Addresses", "list_subnets get_subnet save_subnet delete_subnet next_free_address reserve_address "
                  "release_address scan_subnet"),
    ("Connections", "list_integrations list_integration_types get_integration save_integration delete_integration "
                    "test_integration"),
    ("DNS records", "add_dns_record add_dns_machines move_dns_to_job adopt_dns_record"),
    ("Proxy hosts", "get_proxy get_proxy_options add_proxy_host move_proxy_to_job adopt_proxy_host "
                    "list_proxy_import preview_proxy_import import_proxy_hosts"),
    ("NAS", "get_nas get_nas_overview adopt_nas_item list_nas_shares share_nas_folder add_nas_folder "
            "move_nas_to_job list_nas_updates"),
    ("Certificates", "list_certificates get_certificate save_certificate delete_certificate"),
    ("Machine backups", "list_backups get_backup_server get_backup_setup create_backup_setup sync_backup_jobs"),
    ("Restore tests", "list_restore_tests get_restore_test look_at_restore_copy add_restore_note "
                      "finish_restore_test"),
    ("Backups of Proxer itself", "get_own_backup run_own_backup set_own_backup_target"),
    ("Secrets", "get_secret_store_status list_secrets get_secret reveal_secret put_secret delete_secret generate_secret list_secret_envs "
                "secrets_usage secrets_audit list_secret_approvals approve_secret_use revoke_secret_approval "
                "list_discord_webhooks test_discord_webhook"),
    ("Workspace, history and settings", "list_files read_file history get_commit preview_restore restore_file pending_commits get_git_remote "
                                        "test_git_remote sync_git_remote new_git_remote_key "
                                        "forget_git_remote_host_keys get_settings save_settings "
                                        "list_notification_events get_logs get_audit_log"),
)]


def cell(text: str, words: frozenset[str] = frozenset()) -> str:
    """Text for a table cell of an MDX page: what is typed literally becomes code, the rest is escaped.
    ``words``: names that are code wherever they stand (the actions of a run)."""
    names = "|".join(sorted(map(re.escape, words), key=len, reverse=True)) or "(?!)"
    literal = re.compile(
        r"(?<![`\w/])("
        r"[\w./{}-]*<[\w ]+>[\w./<>@-]*"                    # vms/<name>.yaml, id@instance
        r"|\{[^{}]*\}"                                       # {ok, message}
        r"|[a-z_]+\((?:[^()]|\([^()]*\))*\)"                 # start_job('deploy', name)
        r"|[a-z]+(?:_[a-z]+)+(?:=[a-z]+)?(?![\w(])"           # snake_case names, with_requires=false
        r"|[a-z]+=[a-z]+"                                    # lookup=true
        r"|[a-z]+\.[a-z_.]*[a-z](?![\w(])"                   # options.pilot, set.ask, proxer.yaml
        rf"|(?:{names})(?![\w-])"
        r")")
    out = literal.sub(lambda m: f"`{m[1]}`", text)
    return re.sub(r"`[^`]*`|([{}<>|])", lambda m: m[0] if m[1] is None else "\\" + m[1], out)


def first_sentence(text: str) -> str:
    """Up to the first full stop or question mark that ends a sentence; a long one ends at its first colon."""
    text = " ".join(text.split())
    end = re.search(r"(?<!e\.g)(?<!i\.e)[.?](?= )", text)
    out = text[: end.end()] if end else text
    if len(out) > 170 and (colon := re.search(r": ", out[30:])):
        out = out[: 30 + colon.start()] + "."
    return out if out.endswith(("?", ".")) else out + "."


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    repo = Path(sys.argv[1]).resolve()
    scratch = tempfile.mkdtemp()
    os.environ.update(PROXER_CONFIG_DIR=f"{scratch}/etc", PROXER_WORKSPACE=f"{scratch}/workspace")
    sys.path.insert(0, str(repo / "backend"))
    from proxer import __version__, mcp, mcp_guide  # noqa: PLC0415
    from proxer.main import _scope_allows  # noqa: PLC0415

    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True, check=True).stdout.strip()
    placed = [n for _, names in AREAS for n in names.split()]
    if missing := sorted(set(mcp.BY_NAME) - set(placed)):
        print(f"no area for: {', '.join(missing)}", file=sys.stderr)
        return 1
    if gone := sorted(set(placed) - set(mcp.BY_NAME)) or sorted({n for n in placed if placed.count(n) > 1}):
        print(f"not a tool, or placed twice: {', '.join(gone)}", file=sys.stderr)
        return 1

    actions = frozenset(a for a in mcp.ACTIONS if "-" in a)

    def scope(t) -> str:
        if _scope_allows("secrets", t.method, t.sample):
            return "any"  # the secret store, and who am I: every scope reaches them
        routes = [(t.method, t.sample), *t.also]
        return next(s for s in ("read", "write", "admin") if all(_scope_allows(s, m, p) for m, p in routes))

    def kind(t) -> str:
        return "reads" if t.read_only else "removes or overwrites" if t.destructive else "changes"

    count = {s: sum(1 for t in mcp.TOOLS if _scope_allows(s, t.method, t.sample))
             for s in ("read", "write", "admin", "secrets")}
    out = [START, "",
           f"{{/* Written by scripts/reference/mcp_tools.py from proxer {__version__} ({commit}). Do not edit. */}}", "",
           f"Proxer {__version__} has **{len(mcp.TOOLS)} tools**. `tools/list` shows a token the tools its scope can "
           f"use: {count['read']} with `read`, {count['write']} with `write`, {count['admin']} with `admin` and "
           f"{count['secrets']} with `secrets`.", "", "## Tools by area", ""]
    for title, names in AREAS:
        out += [f"### {title}", "", "| Tool | Scope | Effect | What it does |", "|---|---|---|---|"]
        for name in names.split():
            t = mcp.BY_NAME[name]
            notes = []
            if "confirm" in t.required:
                notes.append("Needs `confirm: true`.")
            out.append(f"| `{name}` | `{scope(t)}` | {kind(t)} | {cell(first_sentence(t.description), actions)} "
                       f"{' '.join(notes)}".rstrip() + " |")
        out.append("")
    out += ["## Guide topics and resources", "",
            "`guide(topic)` returns one of these texts. Each is also a resource with the URI "
            "`proxer://guide/<topic>` and the MIME type `text/markdown`, listed by `resources/list` and read with "
            "`resources/read`.", "", "| Topic | Content |", "|---|---|"]
    out += [f"| `{name}` | {cell(about)} |" for name, (about, _) in mcp_guide.TOPICS.items()]
    out += ["", "## Limits", "", "| Limit | Value |", "|---|---|",
            f"| Protocol versions | {', '.join(f'`{v}`' for v in mcp.PROTOCOL_VERSIONS)} |",
            f"| Text of one tool result | {mcp.MAX_TEXT:,} characters (`MAX_TEXT`) |".replace(",", " "),
            f"| `wait` of `get_job` and `get_deletion` | at most {mcp.MAX_WAIT} s |",
            "| Requests in one JSON-RPC batch | 50 |",
            "| Log lines of `get_job` | 200 by default, `tail` up to 5000 |", ""]
    by_reason: dict[str, list[str]] = {}
    for route, why in mcp.NOT_TOOLS.items():
        by_reason.setdefault(why, []).append(route)
    out += ["## Routes without a tool", "", f"{len(mcp.NOT_TOOLS)} routes of the REST API have no tool, each for a "
            "stated reason (`NOT_TOOLS` in `mcp.py`). `guide('limits')` gives an agent the same list.", "",
            "| Reason | Routes |", "|---|---|"]
    out += [f"| {cell(why)} | {'<br />'.join(f'`{r}`' for r in routes)} |" for why, routes in by_reason.items()]
    out += ["", END]
    text = PAGE.read_text()
    if START not in text or END not in text:
        print(f"{PAGE} has no markers {START} ... {END}", file=sys.stderr)
        return 1
    head, rest = text.split(START, 1)
    PAGE.write_text(head + "\n".join(out) + rest.split(END, 1)[1])
    print(f"{len(mcp.TOOLS)} tools, {len(mcp.NOT_TOOLS)} routes without a tool, proxer {__version__} ({commit})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
