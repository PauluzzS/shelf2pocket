# Security and privacy

- Share only the empty configuration templates. Keep authorized application credentials in `/etc/shelf2pocket/client.json`, outside the repository.
- Interactive sign-in sends your email and login details to PocketBook over HTTPS. The script does not save your password. Provider discovery sends the email and client credentials as query parameters. Keep network traces and proxy logs private.
- Session tokens in `/var/lib/shelf2pocket` grant access to your account. Files have restricted permissions but the application does not encrypt them. Protect backups as well. The cache and reports contain filenames, paths, titles and authors.
- Grant the service account read access only to trusted source directories. After confirmation, eligible books and their embedded metadata are sent to PocketBook.
- When reporting issues, include only the error code, Python version and anonymized steps to reproduce the problem. Keep books, reading lists, account identifiers and credentials out of public issues.
- If a token leaks, stop the timer and revoke the session with the provider. Deleting a local session file alone does not revoke a remote session.
