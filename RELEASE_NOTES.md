# Shelf2Pocket v0.1.1

Hourly sync could stop with `PocketBook HTTP 401 auth` when the session first needed renewal. Shelf2Pocket now sends the previous access token in the Authorization header alongside the refresh token. It saves the renewed session and uses the new access token for subsequent requests.

## Upgrade an existing installation

Run these commands from the v0.1.1 source directory between sync runs. They replace only the sync script and check the upload plan without uploading books.

```sh
sudo install -m 644 src/sync.py /usr/local/lib/shelf2pocket/sync.py
sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/sync.py plan
```

Your configuration, book files and upload history stay in place. If PocketBook still rejects the session, check your client settings and link the same account again as described in the README.

## Tests

Offline tests verify the renewal header, use and storage of the new tokens, and preservation of the existing session after a rejected renewal.
