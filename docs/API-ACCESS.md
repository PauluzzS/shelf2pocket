# PocketBook Cloud access

## What you need

| Credentials | Source | Purpose |
| --- | --- | --- |
| `client_id` and `client_secret` | PocketBook or an authorized administrator of the application | Identifies the client when listing providers and signing in. |
| Email, password and optional one-time code | Your personal account | Links your library during interactive sign-in. |
| Access and refresh tokens | PocketBook after login | Allows the timer to run without storing your password. |

An ordinary account does not automatically supply application credentials. Never enter your password in the `client_secret` field. The script supports password-based providers and an optional one-time code.

## Request access

1. If your administrator set up the service, ask whether the installation already has an authorized client. Never post credentials in an issue.
2. See [PocketBook for partners and developers](https://cloud.pocketbook.com/for-partners-developers). The **Request API key** form asks for a bookstore name. A store signing key is not necessarily the pair of client credentials required here.
3. If you do not operate a bookstore, [contact PocketBook](https://cloud.pocketbook.com/contacts) to ask about individual access. We have not verified a self-service registration process for individuals. The project cannot guarantee access.

Suggested message

> I run a self-hosted Python application that uploads personal EPUBs to my own PocketBook Cloud library. Do you support this use for individuals? How can I register a client for the v2.0 provider login and token refresh endpoints? Can each installation obtain its own credentials, or do you offer a public-client flow without a shared secret? Please specify any distribution and usage conditions.

Do not send passwords, tokens or books. A different login flow may require code changes. Without authorized access, you can still run the offline scan and upload eligible books manually through [PocketBook Cloud](https://cloud.pocketbook.com/).

## Configure a new installation

After installation, edit the empty client settings on the server. Keep both values quoted in JSON. The file must remain outside the repository.

```sh
sudoedit /etc/shelf2pocket/client.json
sudo chown root:shelf2pocket /etc/shelf2pocket/client.json
sudo chmod 640 /etc/shelf2pocket/client.json
sudo -u shelf2pocket python3 -B /usr/local/lib/shelf2pocket/selection.py
/usr/local/bin/shelf2pocket-link
```

The scan is local. The last command contacts PocketBook. Typing **yes** starts the first upload. See the [README](../README.md) to enable the timer afterwards.

## Existing installations

Confirm that you have permission to use your configured client. Public examples and successful logins do not establish permission to reuse or distribute credentials. See [third-party notices](../THIRD_PARTY.md) for background.

A working session does not guarantee that a new login will succeed. When changing clients, use credentials approved for the new client and link a fresh session.

See the [API documentation](https://cloud.pocketbook.digital/api.php), [terms of use](https://cloud.pocketbook.com/terms-of-use) and [security guidance](../SECURITY.md).
