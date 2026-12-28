#!/usr/bin/env bash
# The settings form of the installer as a terminal draws it: the real function of install/proxer.sh, in tmux, with
# stand-ins for the commands of a Proxmox host. Prints the screen with its colour codes. Nothing is installed.
#   installer-form.sh <proxer checkout>
set -Eeuo pipefail
if [[ "${2:-}" != run ]]; then
  s="proxer-form-$$"
  tmux -L "$s" -f /dev/null new-session -d -x 96 -y 36 "TERM=screen-256color bash '${BASH_SOURCE[0]}' '$1' run"
  trap 'tmux -L "$s" kill-server 2>/dev/null || true' EXIT
  sleep 2
  tmux -L "$s" capture-pane -e -p -N
  exit
fi
PROXER_SH_LIB=1 source "$1/install/proxer.sh"
pct() { return 1; }
qm() { return 1; }
ip() { return 0; }
pvesh() { echo 150; }
hostname() { echo pve; }
PROXER_STORAGE=local-lvm PROXER_TEMPLATE_STORAGE=local PROXER_VM_STORAGE=local-lvm
defaults
REPO_URL=https://github.com/Bernotese/proxer.git
settings_form
