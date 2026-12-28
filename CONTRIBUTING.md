# Writing the Proxer documentation

The rules every page of this site follows. Read them before you write or change a page.

## Who reads this

Somebody who runs a Proxmox homelab: they know what a VM, an LXC container, SSH, DNS and a reverse proxy are and
have used a terminal. They do not know Proxer, and they may not know git, YAML schemas, cloud-init or MCP in
depth. They come with a task ("set up backups", "connect an agent") or a question ("what happens when I press
Roll out?"). Write for that person. Do not explain what a VM is; do explain every word Proxer gives a meaning
of its own (workspace, rollout, module, baseline, drift, hub, app set, run, job, connection, approval).

## The four kinds of page

Each page is one of these. Do not mix them.

| Kind | Where | Answers | Shape |
|------|-------|---------|-------|
| Concept | `concepts/` | How does it work, and why? | Prose with a diagram. No click paths. |
| Runbook | `setup/`, `operate/`, parts of `ai/` | How do I get from A to B, once? | Before you start, numbered steps, check that it worked, when it fails. |
| Guide | `machines/`, `software/`, `network/`, `storage/`, `automation/` | How do I use this part day to day? | One section per task, each with steps, the YAML it writes, and what to watch for. |
| Reference | `reference/` | What exactly are the fields, flags, routes? | Tables and short entries, complete, no narration. |

A runbook has this skeleton (leave a part out only when it is empty):

```mdx
<p class="lead">One or two sentences: what you have at the end.</p>

## Before you start      ← what must be true, as a short list; time needed if it is more than a few minutes
## Steps (named for what they do, e.g. "Install", "Create the token")   ← <Steps>, one action per step
## Check that it worked  ← a command or a place in the UI, and what it shows when all is well
## When something fails  ← symptom → cause → fix, the cases that really happen
## Next                  ← one to three links
```

## Truth

- **Everything is checked against the code** of `github.com/Bernotese/proxer` at `main` (and the hub at
  `github.com/Bernotese/proxer-hub`). The Markdown files in `proxer/docs/` are a good source, but they can be behind:
  when the docs and the code differ, the code wins. Never write from memory or from what such a tool usually does.
- Names of pages, buttons, fields and states are written exactly as the UI shows them (`frontend/src`), names
  of CLI commands and flags as `backend/proxer/cli.py` has them, routes as `main.py` and the `*_api.py`
  files have them, fields as `models.py` has them, defaults as the code sets them.
- A command or a YAML example must work as written. No invented flags, no invented output. Output that is shown
  is what the code prints (shorten with `…`, never make up).
- If you cannot verify something, leave it out and note it in your hand-over notes. A shorter true page beats a
  longer one with a guess in it.
- Say what a thing does **not** do when a reader would expect it (for example: a backup of Proxer does not
  contain the disks of the machines).
- Version: the documentation describes Proxer **0.25**. Write "since 0.21" only where a reader on an older
  version would otherwise be confused; do not narrate history.

## Depth

Explain the mechanism, not only the click. For each feature a reader should learn: what it is for, what happens
when they use it (which file is written, what runs, on which system), what it needs, how to see that it
worked, and what the limits are. Leave out: implementation detail that changes nothing for the user (class
names, internal function names), lists of every option where a reference page has them (link there), marketing.

A guide page is usually 600 to 1800 words. A page that grows beyond that is probably two pages; say so in
your hand-over notes instead of cutting content.

## Language

- American English ("color", "behavior"), like the UI.
- Second person, present tense, active voice: "Proxer writes the file", "choose **Install**".
- Short sentences. One idea per sentence. Put the condition first: "If the build fails, open the run."
- No filler and no sales talk: not "simply", "just", "easily", "powerful", "seamless", "robust", "leverage",
  "in order to", "it's worth noting", "let's", "dive in", "under the hood", "out of the box". No rhetorical
  questions, no exclamation marks, no emojis.
- No em dashes. Use a period, a comma, a colon or parentheses.
- Do not start a page by restating its title, and do not end it with a summary of itself.
- One name per thing, the UI's name, everywhere. The glossary (`reference/glossary`) is the list. In
  particular: **machine** (a VM, a container or a physical host; "VM" and "container" only when the
  difference matters), **workspace** (the git repository with the YAML), **rollout** / **roll out** (noun /
  verb), **run** (one execution), **job** (a saved definition of runs), **module**, **baseline**, **hub**
  (lower case), **app** and **app set**, **connection** (to an external system; the old word "integration" is
  not used in text), **drift**, **secret**, **approval**, **Proxmox VE** on first mention then **Proxmox**,
  **web UI** (not "GUI", "frontend", "dashboard" unless the page Overview is meant).
- UI elements are **bold**: pages, buttons, fields, tabs, states. Where to find something is written with the
  `<Ui>` component: `<Ui path="Settings > Connections" />`. Keys are `<kbd>`: `<kbd>Ctrl</kbd> <kbd>K</kbd>`.
- `code` is for what is typed or read literally: commands, file names, paths, field names, values, routes.
  Never for emphasis. Placeholders are `<angle-brackets>` inside code and explained right after.
- Headings are sentence case, say what the section does ("Restore to a new host", not "Restoring" or
  "Restore Process"), and are never a question. `##` for sections, `###` inside them, nothing deeper.
  The page title comes from the frontmatter; a page has no `#` heading of its own.
- Lists are for things that are a list (steps, options, requirements). Reasoning is prose.
- Numbers with units and a space: `2 GB`, `512 MB`, `30 s`. Ports and IDs in code.
- Example names and addresses are always the same: Proxmox node `pve`, machines `web01`, `db01`, `docs01`,
  network `10.0.0.0/24`, gateway `10.0.0.1`, Proxer at `https://proxer.home.arpa:8443` (always with the port, 8443 is the default), domain `home.arpa`,
  user `admin`, token `pxr_…`. No real names, addresses, domains or tokens, ever.

## The file

Pages are MDX files in `src/content/docs/<section>/<slug>.mdx`. The slug is fixed by `sidebar.mjs`; do not
rename, add or remove pages without changing it there.

```mdx
---
title: Back up Proxer            # sentence case, at most about 40 characters, what the reader does or learns
description: One sentence for search results and link previews, 80 to 160 characters, no trailing "in Proxer".
sidebar:
  label: Backup                  # only when the title is too long for the navigation
---
import { Steps, Tabs, TabItem, LinkCard, CardGrid, FileTree } from '@astrojs/starlight/components';
import Shot from '../../../components/Shot.astro';
import Diagram from '../../../components/Diagram.astro';
import Lamp from '../../../components/Lamp.astro';
import Ui from '../../../components/Ui.astro';

<p class="lead">What the reader has or knows at the end of this page, in one or two sentences.</p>
```

Import only what the page uses.

- **Links** to other pages start at the root and end with a slash: `[Back up Proxer](/operate/backup/)`,
  with an anchor `[the passphrase](/operate/backup/#the-passphrase)`. The site adds its base path itself.
  The link text says where it leads; never "here" or "this page". Link a term the first time a page uses it,
  not every time. Links to code go to `https://github.com/Bernotese/proxer/blob/main/…` and are rare.
- **Code blocks** always name their language (`bash`, `yaml`, `json`, `text`, `ini`, `python`, `diff`).
  A file gets its path as title: ` ```yaml title="vms/web01.yaml" `. A shell block says where it runs when
  that is not obvious: `title="On the Proxmox host"`, `title="In the Proxer container"`, `title="On your computer"`.
  No `$` or `#` prompt in front of commands. Mark the lines that matter with `{2-3}` or `ins=`/`del=`.
- **Steps** of a procedure are `<Steps>` around an ordered list. One action per step, the result of the action
  in the same step.
- **Alternatives** (UI / CLI / API, VM / container) are `<Tabs>` with `<TabItem label="…">`. The order is
  always Web UI, CLI, API, and the UI tab is never left out when the UI can do it.
- **Notes** are rare, at most two or three on a page, and never stacked:
  `:::note` for something easy to miss, `:::tip` for a shortcut, `:::caution` for what can cost time or cause
  an outage, `:::danger` only for what destroys data or locks you out. No note for ordinary information.
- **Tables** for anything with the same fields per entry (settings, flags, fields). First column is the name
  in code. Keep cells short; a cell that needs a paragraph is a section.
- **States** of the UI are written with `<Lamp>`: `<Lamp tone="ok">running</Lamp>`, tones `ok`, `busy`,
  `warn`, `drift`, `bad`, `off`, `none`, as the UI shows them.
- **File trees** use `<FileTree>`.

## Pictures

A picture is used where it saves a paragraph: a page of the UI the reader has to find their way on, a flow
between systems, a structure. Not as decoration, and not for something a code block shows better.

- **Screenshots** are made centrally, with demo data, in light and dark. In the page write
  `<Shot name="machines-list" alt="The Machines page with five machines, one of them with drift" caption="…" />`.
  `name` is lower case with hyphens, `<page>-<what>`. The `alt` text describes what is on the picture;
  the optional caption says what the reader should notice. Then add a line to your shot list (see the
  hand-over) with: the name, the address in the UI (`#/machines`), the state that has to be visible, and
  the part of the page if it is not the whole page. Expect one to three screenshots on a guide or runbook page,
  none on reference pages.
- **Diagrams** of flows and sequences are Mermaid code blocks (` ```mermaid `): `flowchart LR` or `TD`,
  `sequenceDiagram`, `stateDiagram-v2`. Keep them small (at most about ten nodes), label the arrows, no colors or
  styles in the diagram (the site styles them). Central diagrams that need more care are drawn as SVG
  (`<Diagram name="…" alt="…" />`, files in `src/diagrams/`); ask for one in your hand-over notes instead of
  drawing it.

## Check before you hand over

- `npm run build` passes (it checks every internal link).
- Every command, flag, field, route, default and UI label on the page was looked up in the code.
- No word from the filler list, no em dash, no real name or address.
- The page reads top to bottom without needing another page open, and links to the pages that go deeper.
