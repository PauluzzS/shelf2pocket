# Shelf2Pocket

*From your local bookshelf to your PocketBook Cloud.*

[Anti-Capitalist Software License 1.4](LICENSE) · Source-available · Copyright © 2026 Paul Smits

Upload EPUBs from a folder on a Linux server to your PocketBook Cloud library. A systemd timer checks for new books every hour. Your original files stay in place. The service never requests a cloud overwrite or deletion and needs no inbound network port.

**Check [API access](docs/API-ACCESS.md) before installing.** Uploads require an authorized PocketBook API client and a personal account. This project ships with empty client settings. PocketBook advertises a partner application process for bookstores. We have not verified a self-service registration option for individuals. You can scan files and run the tests offline.

## What gets uploaded?

| What the scanner finds | What happens |
| --- | --- |
| An EPUB in the source folder or a subfolder | Eligible after five minutes without changes, subject to validation and duplicate checks. |
| A hidden file, symlink or excluded directory | Ignored. The example configuration skips folders named `Excluded` at any depth. |
| A broken ZIP, missing resource or unreadable chapter | Skipped with a reason in the local report. |
| Identical content, matching filename or matching title and author | The scanner keeps the first eligible copy. Different editions can match. |
| A book deleted locally | The cloud copy stays in place. |
| A book deleted from the cloud | If the local upload ledger records it, the script normally skips it on subsequent runs. |

Move only complete EPUBs into the source folder. The five-minute delay cannot guarantee that a file is complete. Reading positions, notes and deletions do not sync back to the server.

## Install on Debian

Use a fresh systemd installation with Python 3.11 or newer and sudo. Run these commands from the extracted project directory. The installer stops if it finds an existing Shelf2Pocket installation or a user named `shelf2pocket`. **Do not use it to upgrade a running instance.** Avoid running two uploaders against the same library.

1. Replace `/srv/books` with an existing, permanently mounted directory outside home and temporary directories. Choose a path without spaces or special characters. Start with one EPUB you are authorized to upload.

   ```sh
   sudo apt update
   sudo apt install python3 python3-lxml python3-requests sudo
   sudo sh install.sh /srv/books
   ```

2. Check that the service user can read the books and traverse their parent directories. Set `exclude_directories` to the folder names you want to skip, then run the offline scan. Matching ignores case. Use `[]` to allow all non-hidden subfolders.

   ```sh
   sudo -u shelf2pocket test -r /srv/books && echo 'Source is readable'
   sudoedit /etc/shelf2pocket/config.json
   sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/selection.py
   ```

   The three numbers show the selected file count, total bytes and skipped file count. Review the private report in `/var/lib/shelf2pocket/selection.json`. Check that only intended books appear in the selection before linking your account. To exclude a book during upload planning, copy its `key` from the report into `exclude_keys`.

3. Follow the [client setup guide](docs/API-ACCESS.md). Enter the two application credentials in the client file. Enter your personal password only at the interactive prompt.

   ```sh
   sudoedit /etc/shelf2pocket/client.json
   /usr/local/bin/shelf2pocket-link
   ```

   Review the account and counts. Typing **yes** stores the session and starts the first upload immediately. Any other answer cancels before saving the new session. For a remote login, use an interactive terminal such as `ssh -t user@host /usr/local/bin/shelf2pocket-link`.

4. Review the next run without uploading, then enable the timer.

   ```sh
   sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/sync.py plan
   sudo systemctl enable --now shelf2pocket.timer
   systemctl list-timers shelf2pocket.timer
   ```

## Documentation

- [API access](docs/API-ACCESS.md) explains how to ask PocketBook for credentials.
- [Operations](docs/OPERATIONS.md) covers configuration, logs, limits and troubleshooting.
- [EPUB recovery](docs/RECOVERY.md) explains local checks and safe repacking.
- [Security](SECURITY.md) describes account data and private files.
- [Third-party notices](THIRD_PARTY.md) lists dependencies and design references.
- [Publishing](docs/PUBLISHING.md) covers release checks and Git commands.

## Offline tests

Install `python3-venv` if needed. The tests generate small example books and simulate cloud responses. They do not require a PocketBook account.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
```

## Status and license

Shelf2Pocket includes offline tests. Test your own login and one upload before adding a large collection. PocketBook can change its API.

Copyright © 2026 Paul Smits. The original code and documentation are available under the [Anti-Capitalist Software License 1.4](LICENSE). Check the eligibility conditions before using, modifying or distributing the software. Keep the copyright and permission notices in all copies and modified versions.

[Third-party components](THIRD_PARTY.md) retain their own licenses. The project license does not grant access to PocketBook Cloud.
