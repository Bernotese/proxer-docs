# Screenshots

Every picture in `public/shots/` is taken by a script from a demo of Proxer with sample data. One command takes all of
them again, in light and dark:

```bash
node scripts/shots/shots.mjs --proxer ../proxer
```

The demo is the real program and the real web UI. Only the outside is a stand-in: the Proxmox API, the machines behind
SSH, the DNS servers, the reverse proxy, the NAS and the backup server are the fakes of Proxer's own tests. The demo
refuses every connection that leaves this machine, and no real machine is needed. The one exception are the logos of the
dashboard: `curl` gets them from the public collection.

The browser opens the demo as `https://proxer.home.arpa:8443`, the address an installed Proxer has, through a small TLS
server inside `shots.mjs`. The web UI prints the address it was opened with, for example for the MCP server.

## What you need

1. A checkout of [Proxer](https://github.com/Bernotese/proxer) in the version to photograph, with its Python packages
   (the `dev` extras too) and the built web UI:

   ```bash
   git clone https://github.com/Bernotese/proxer.git ../proxer
   cd ../proxer/backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
   cd ../frontend && npm ci && npm run build
   ```

2. In this repository: `npm ci`, then Playwright with its browser. It is not a dependency of the site:

   ```bash
   npm install --no-save playwright && npx playwright install chromium
   ```

   With Playwright installed elsewhere, name the folder that holds its `node_modules` in `PLAYWRIGHT_DIR`.

3. `openssl`, and `tmux` and `whiptail` for the picture `installer-form`.

`PROXER_SRC` can take the place of `--proxer`.

## Take some of them

```bash
node scripts/shots/shots.mjs --proxer ../proxer --only drift-list,checks-page   # by name
node scripts/shots/shots.mjs --proxer ../proxer --scene guide                   # all of one scene
node scripts/shots/shots.mjs --proxer ../proxer --theme light --out /tmp/shots  # one mode, another folder
```

To look at a scene in the browser, start the demo by itself. It prints `ready` when it can be opened. The user is
`admin`, the password is the constant `PASSWORD` in `shots.mjs`.

```bash
../proxer/backend/.venv/bin/python scripts/shots/demo.py --proxer ../proxer --scene main --port 8790
node scripts/shots/shots.mjs --proxer ../proxer --only drift-list --url main=http://127.0.0.1:8790
```

The script prints a line per picture. `FAILED` means that a step found nothing to click, `LARGE` that the file is over
350 KB even at the smaller scale, and `PROBLEM` that a part of the sample data could not be made. It ends with an error
when a picture failed. Look at every new picture before you commit it.

## The files

| File | What it is |
| --- | --- |
| `shots.yaml` | One entry per picture: the page, the steps before it, the part to cut out |
| `shots.mjs` | Starts the demo, opens the pages, writes `<name>-light.png` and `<name>-dark.png` |
| `demo.py` | The demo: Proxer with stand-ins for everything outside, one state per scene |
| `seed_main.py` | The sample data of the scenes `main`, `changes`, `replace`, `guide`, `lab`, `states`, `services` and `assistant` |
| `installer-form.sh` | The settings form of the installer in a terminal, with stand-ins for the commands of the host |

### Scenes

| Scene | State |
| --- | --- |
| `empty` | The first login, with nothing set up |
| `fresh` | Connected to Proxmox, no image and no machine |
| `image` | An image is built, no machine yet |
| `first` | The first machine runs, with software on it |
| `main` | A homelab in use: machines, apps, jobs, backups, findings |
| `changes` | As `main`, with saved changes that are not rolled out |
| `replace` | As `main`, with a machine that would have to be rebuilt |
| `guide` | As `main`, in the middle of the guided backup set-up |
| `lab` | As `main`, with two more apps and without failures: the map and the documentation of the lab |
| `states` | As `main`, with a machine in each of several states, users and a draft |
| `services` | As `main`, with smart plugs in Home Assistant, a deployz with apps, and the daily summary |
| `assistant` | As `main`, with the AI mode and a conversation (recorded answers of the model), and the secrets in two vaults of 1Password |

### Fields of an entry

| Field | Meaning |
| --- | --- |
| `name` | The name used in `<Shot name="…">` |
| `scene` | The scene, `main` without it |
| `route` | The page, for example `#/machines`. `{run:…}` and `{test}` stand for the ID of a run or restore test of the demo |
| `steps` | What happens before the picture: `click`, `check`, `fill`, `select`, `press`, `scroll`, `hide`, `wait` |
| `element` | Cut out this part, with 16 px of the page around it. Without it: the page |
| `width`, `height` | The size of the window, 1280 × 800 without them |
| `terminal` | A script whose output is drawn as a terminal, in place of a page |
| `main` | Leave out the side bar |
| `from`, `until`, `before` | Start the picture at this part, end it below this part, end it above this part |
| `dialog` | Keep the window as it is: for what is placed in relation to the window |
| `settle` | Wait this long after the page is loaded, in ms |
| `setup` | Show the set-up of the first login, which is put away in all other pictures |

A part (`element`, `until`, the target of a step) is a CSS selector, or one of `{role, name}`, `{label}`, `{text}` and
`{css, has}`, with `nth` for one of several and `exact: false` for a part of the text.
