# Screenshots for package A (set up and first steps)

One row per `<Shot name="…" />`. The address is the part after the host of the web UI. All shots use the example
names of the docs: node `pve`, machines `web01`, `db01`, `docs01`, network `10.0.0.0/24`, user `admin`.

| Name | Used on | Address | State and data the instance needs | Part of the page |
|---|---|---|---|---|
| `rollout-first-machine` | start/quickstart, setup/first-machine | `#/rollout/web01` | `web01` is saved (VM, image `ubuntu-26.04`, 2 cores, 2048 MB, 20 GB) and not rolled out; its image is built | Whole page: the four stages, the plan line `create web01`, the button **Roll out web01** |
| `tour-layout` | start/tour | `#/machines` | Three machines (`web01`, `db01`, `docs01`), all rolled out and running | Whole window including the side bar and the tabs of the area Machines |
| `overview-needs` | start/tour | `#/` | The same three machines; one or two open points in the list at the top (for example pending updates on `db01`, one change not rolled out) | Whole page: the list of what needs attention, the cards **Machines**, **Where there is room**, **Today** |
| `requirements-groups` | start/tour | `#/requirements` | No backup server and no notification channel set up, so that all three groups have entries | Whole page with the three groups |
| `open-changes-bar` | start/tour | any page, for example `#/machines` | `web01` rolled out, then its cores changed from 2 to 4 and saved; one more saved change | Only the bar at the top with **Review and roll out**, cropped with a little of the page below |
| `installer-form` | setup/install | none (terminal) | `install/proxer.sh` started without `-y` on a Proxmox host; container ID 150, DHCP | The whiptail settings form in the terminal, default values, **Install** visible |
| `first-login-setup` | setup/first-login | `#/` | Fresh workspace (no modules, no images), first login as `admin`; hub reachable | The dialog **Set up this workspace**: set **Base setup** with its modules, the list of images with the newest Ubuntu selected |
| `settings-ready` | setup/first-login | `#/settings/ready` | Right after the setup dialog: connection works, SSH key and storage present, no image built yet | Only the card **Ready to roll out?** |
| `images-built` | setup/first-image | `#/images` | One image (`ubuntu-26.04`), built once | The image card with the lamp **built**, its facts and the template with VM ID |
| `machine-editor-preview` | setup/first-machine | `#/vms/new` | New VM `web01`, steps 1 to 3 filled in (image `ubuntu-26.04`, 2 cores, 2048 MB, 20 GB, DHCP), step **Preview** open | Whole page: the row of four steps, the blueprint with the YAML, the plan line, the card **Your machine** |
| `users-list` | setup/users-and-login | `#/users` | Accounts `admin` (admin), one operator, one viewer; one API token; no login provider; one machine group | Whole page, long shot: roles, accounts, **API tokens**, **Login provider**, **Machine groups** |
| `connection-new` | setup/connections | `#/integrations/new` | Application Technitium DNS chosen, address `http://10.0.0.53:5380`, a secret selected, **Test connection** pressed with a green result | The cards **Application**, **Credentials**, **Zone** and the result line |
| `notifications-channels` | setup/notifications | `#/notifications` | Two channels: one Discord (opened, webhook from the secret store, a few events ticked) and one ntfy | Whole page |
| `settings-git-remote` | setup/git-remote | `#/settings/git` | Git remote set to `git@github.com:example/homelab.git`, branch `main`, host key trusted, last push successful | Only the card **Git remote** with the key, the fields, the buttons and the status lines |

`setup/requirements` and `setup/proxmox-cluster` have no screenshot.
