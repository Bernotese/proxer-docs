# Shot list D: network, storage, backups of machines, automation

Example names of `CONTRIBUTING.md`: node `pve`, machines `web01`, `db01`, `docs01`, network `10.0.0.0/24`.

| Name | Address | What has to be visible | Part of the page |
|---|---|---|---|
| `addresses-subnet` | `#/subnets` | One subnet `10.0.0.0/24` with its table of addresses: some used by machines, a reserved one, the next free one | the subnet's card |
| `dns-records-states` | `#/dns` | One DNS connection with records in the states ok, missing, different and conflict | whole page |
| `proxy-hosts-states` | `#/proxy` | A Nginx Proxy Manager connection with hosts in the states ok, different (with the named settings) and conflict, and the card with certificates from the secret store | whole page |
| `certificates-list` | `#/certificates` | Two certificates, one valid with its next renewal, one whose last renewal failed | whole page |
| `storage-nas` | `#/storage/nas` | A TrueNAS connection `nas`: a pool with its usage, disks with temperature, one dataset, one volume, NFS and SMB shares, one of them different | whole page |
| `backups-setup-guide` | `#/backups` | A setup `pbs` in progress: the steps up to the backup server done, "Storage in Proxmox" to do with its command, the rest waiting | the card "Setup of …" |
| `backups-machines` | `#/backups` | Backup server connected; `web01` backed up, `db01` overdue, `docs01` without a backup; a schedule and a restore test result in the table; the card of the server with retention | whole page |
| `backups-restore-dialog` | `#/backups`, menu of `docs01`, **Restore…** | A backup is chosen, "Back up the current state first" is on, the name is not typed yet | the dialog |
| `restore-test-report` | `#/backups/test/<id>` | A test of `db01`, result "passed, with gaps", with facts, checks (fine and not checked) and steps | whole page |
| `jobs-editor` | `#/jobs/def/weekly-upgrade/edit` | The job `weekly-upgrade`: pipeline preview, the first stage and a step with the matching machines | upper part of the page |
| `schedules-list` | `#/schedules` | Two jobs, one image rebuild, the drift check, the update check and the certificate renewal, one entry with a failed last run | whole page |
| `checks-page` | `#/checks` | All eight checks, "Disk space" on, "Restore tests" off with the button **Switch on**, one row told to a channel, one with "nobody" in amber | whole page |
| `runs-failed-run` | `#/jobs/<id>` | A failed run of `weekly-upgrade`: the card "What failed" with `web01`, the pipeline with a red step, the log of that step | whole page |
| `deletions-waiting` | `#/deletions` | One waiting request of the token `agent` to destroy `docs01` with its disk, and one decided request below | whole page |
