# Screenshots: Operate Proxer

Each one is needed in light and dark. Example names only (`pve`, `web01`, `10.0.0.0/24`, `home.arpa`).

| Name | Page | Address | State and data | Part |
|---|---|---|---|---|
| `backups-proxer-itself` | operate/backup | `#/backups` | Card "Proxer itself": backups in the container are fine, the copies on the NAS too | The card only |
| `proxer-update-available` | operate/update | `#/proxer-update` | Logged in as admin, a newer release is available with one entry under "Breaking changes" and several under "What changes"; the update can start (**Update now** is active), a rollback point exists | Whole page, down to "This installation" |
| `proxer-service` | operate/service | `#/service` | Logged in as admin, no run is going, nothing unsaved; a certificate for `proxer.home.arpa` with some months left | Whole page without the side bar, down to "Certificate of the web UI" |
