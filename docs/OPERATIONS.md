# Operating Shelf2Pocket

## Routine checks

The timer schedules a run at the top of each hour. A persistent timer can catch up after downtime. The service exits when the run finishes. An inactive service is normal if the timer is active and the last run succeeded.

| Command | Purpose |
| --- | --- |
| `systemctl status shelf2pocket.timer` | Check the next run. |
| `sudo journalctl -u shelf2pocket.service -n 40 --no-pager` | Review recent results. |
| `sudo systemctl start shelf2pocket.service` | Run an actual sync now. |
| `sudo systemctl disable --now shelf2pocket.timer` | Stop future runs. An active upload can still finish. |
| `sudo systemctl enable --now shelf2pocket.timer` | Resume the hourly schedule. |

For a local scan, run `sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/selection.py` when no sync is running. To compare with the cloud, run `sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/sync.py plan`. Planning reads the cloud library and may refresh the session. It uploads no files.

## Files and directories

| Path | Purpose |
| --- | --- |
| `/usr/local/lib/shelf2pocket/LICENSE` | [ACSL 1.4](../LICENSE) with Paul Smits’s copyright notice. |
| `/usr/local/lib/shelf2pocket/selection.py` | EPUB validation and selection. |
| `/usr/local/lib/shelf2pocket/sync.py` | Sign-in, planning, uploads and recording results. |
| `/usr/local/bin/shelf2pocket-link` | Interactive sign-in as the service user. |
| `/etc/shelf2pocket/config.json` | Source directory and exclusions. |
| `/etc/shelf2pocket/client.json` | Private API client credentials. |
| `/var/lib/shelf2pocket/session.json` | Account ID, session tokens and expiry. |
| `/var/lib/shelf2pocket/cache.json` | Cached metadata for unchanged files. |
| `/var/lib/shelf2pocket/selection.json` | Local candidates and reasons for skipped files. |
| `/var/lib/shelf2pocket/sent.json` | Uploaded content hashes and title keys. Preserve this ledger during migration. |
| `/etc/systemd/system/shelf2pocket.service` | Restricted service with a read-only source directory. |
| `/etc/systemd/system/shelf2pocket.timer` | Hourly schedule. |

To move the source, update the configuration and the installed service directives `RequiresMountsFor` and `ReadOnlyPaths`. Run `sudo systemctl daemon-reload` afterwards. The installer configures these paths on a fresh installation.

## Selection and uploads

The scanner checks the ZIP entries and CRCs, media type, package metadata, manifest resources and reading order. XHTML chapters must parse as XML and have a body. This is a basic check. It cannot certify full EPUB compliance or detect every missing passage. Files over 512 MiB and archives expanding to 1 GiB or more are skipped. The machine needs enough memory to read each book.

The planner reads pages of up to 100 cloud entries until it receives an empty page. It checks hashes, filenames, metadata and the local ledger. If the cloud omits a checksum, equal file size alone may suppress an upload. Compare editions manually when in doubt. Renaming a file does not change its title or author.

Files larger than 48 MiB upload in 5 MiB chunks. The script requests no overwrite. It checks the returned size and any available MD5 checksum, then looks up the first upload of each run in the cloud library. Routine runs do not download and compare every book.

## Troubleshooting

| Message or symptom | What to check |
| --- | --- |
| `0 new` | Review the selection, exclusions and ledger. A successful run may have nothing to upload. |
| `CRC` or `BadZipFile` | Check the source using the [recovery guide](RECOVERY.md). |
| `missing resource` | A manifest entry points to a missing file or an incorrect path. |
| `recent, empty or too large` | Check the size and wait at least five minutes after the last write. |
| HTTP 401 or 403 | Check authorization and client settings. Link the same account again if needed. |
| HTTP 413 or 400 | Check file size, the API response status and current upload requirements. |
| First upload is not yet visible | Wait for cloud processing, then run the planner before retrying. |
| `BlockingIOError` | Another sync may hold the lock. |
| Service skipped | Check for a saved session and a mounted source volume. |

An upload error ends the current run. The next run checks the cloud inventory again before retrying pending books. The service timeout is 45 minutes.
