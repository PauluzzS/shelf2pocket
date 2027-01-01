from selection import (
    CONFIG_PATH,
    ROOT,
    STATE,
    EXCLUDED,
    EXCLUDED_KEYS,
    key,
    norm,
    need,
    readbook,
    save,
    scan,
)
import hashlib, json, os, time
from pathlib import Path
import requests, fcntl, sys, getpass
from urllib.parse import quote, unquote

BASE = "https://cloud.pocketbook.digital/api/v2.0/"
TOKEN = STATE / "session.json"
LEDGER = STATE / "sent.json"
session = requests.Session()
session.trust_env = False


def call(method, route, token=None, **kwargs):
    headers = kwargs.pop("headers", {})
    if token:
        headers["Authorization"] = "Bearer " + token
    resp = session.request(
        method,
        BASE + route,
        headers=headers,
        timeout=(15, 240),
        allow_redirects=False,
        **kwargs,
    )
    if resp.status_code not in (200, 201):
        raise ValueError(
            "PocketBook HTTP " + str(resp.status_code) + " " + route.split("/")[0]
        )
    return resp.json()


def tokens(r):
    need(
        r["access_token"] and r["refresh_token"], "The server did not return a session"
    )
    return dict(
        access=r["access_token"],
        refresh=r["refresh_token"],
        until=time.time() + int(r["expires_in"]) - 300,
    )


def login():
    need(sys.stdin.isatty(), "An interactive terminal is required")
    config = json.loads(Path("/etc/shelf2pocket/client.json").read_text())
    need(
        all(config.get(k) for k in ("client_id", "client_secret")),
        "Configure your API client credentials first",
    )
    config = {k: config[k] for k in ("client_id", "client_secret")}
    email = input("PocketBook email: ").strip()
    options = call(
        "GET", "auth/login", params=dict(config, username=email, platform="desktop")
    )["providers"]
    options = [
        p for p in options if p.get("logged_by", "password") in ("password", None, "")
    ]
    need(options, "No password-based login provider found")
    for n, p in enumerate(options, 1):
        print(n, p["name"])
    provider = (
        options[int(input("Select a provider number: ")) - 1]
        if len(options) > 1
        else options[0]
    )
    info = dict(config, username=email, shop_id=provider["shop_id"])
    alias = provider["alias"]
    if provider.get("is_2fa_enabled"):
        call(
            "POST",
            "auth/initiate-login",
            json=dict(
                config, email=email, provider=alias, shop_id=str(provider["shop_id"])
            ),
        )
        info["2fa_code"] = getpass.getpass("One-time code: ")
    info["password"] = getpass.getpass("PocketBook password (hidden): ")
    r = tokens(call("POST", "auth/login/" + quote(alias, safe=""), json=info))
    info.clear()
    user = call("GET", "user", r["access"])
    need(user.get("user_id") is not None, "Unknown account")
    r["id"] = str(user["user_id"])
    if TOKEN.exists():
        need(
            json.loads(TOKEN.read_text())["id"] == r["id"],
            "This installation is linked to another account",
        )
    return r


def inventory(access):
    rows = []
    while True:
        page = call("GET", "books", access, params={"offset": len(rows), "limit": 100})
        entries = page["items"]
        if not entries:
            break
        rows.extend(entries)
        need(
            len(
                {
                    (
                        x["id"]
                        if x.get("id") is not None
                        else x.get("fast_hash") or x["path"]
                    )
                    for x in rows
                }
            )
            == len(rows),
            "Duplicate entries in the cloud inventory",
        )
    return rows


def plan(books, remote, ledger):
    hashes = set()
    names = set()
    titles = set()
    unknown = set()
    sizes = set()
    for x in remote:
        meta = x.get("metadata") or {}
        title = x.get("title") or meta.get("title")
        author = meta.get("authors")
        hashes.add(x.get("md5_hash"))
        if not x.get("md5_hash") and x.get("bytes"):
            sizes.add(int(x["bytes"]))
        for k in ("path", "name"):
            if x.get(k):
                names.add(Path(unquote(x[k])).name.casefold())
        if title:
            titles.add(key(title, author))
            if not author:
                unknown.add(norm(title))
    pending = []
    for b in books:
        if b["key"] in EXCLUDED_KEYS:
            continue
        name = Path(b["path"]).name.casefold()
        if (
            b["sha"] in ledger
            or b["key"] in ledger.values()
            or b["md5"] in hashes
            or name in names
            or b["key"] in titles
            or norm(b["title"]) in unknown
            or b["size"] in sizes
            or (
                not b["author"]
                and any(k.startswith(norm(b["title"]) + "|") for k in titles)
            )
        ):
            continue
        pending.append(b)
    return pending


def main(mode):
    os.umask(0o077)
    need(CONFIG_PATH.is_file(), "Missing configuration")
    with (STATE / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run_locked(mode)


def run_locked(mode):
    if mode != "login":
        need(TOKEN.exists(), "Link your account first")
    r = login() if mode == "login" else json.loads(TOKEN.read_text())
    if time.time() > r["until"]:
        r = dict(
            tokens(
                call(
                    "POST",
                    "auth/renew-token",
                    # PocketBook also requires the previous bearer token on renewal.
                    token=r["access"],
                    json=dict(grant_type="refresh_token", refresh_token=r["refresh"]),
                )
            ),
            id=r["id"],
        )
        save(TOKEN, r)
    token = r["access"]
    user = call("GET", "user", token)
    need(str(user["user_id"]) == r["id"], "Account check failed")
    remote = inventory(token)
    good, skip = scan()
    save(STATE / "selection.json", dict(books=good, skipped=skip))
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
    pending = plan(good, remote, ledger)
    size = sum(x["size"] for x in pending)
    print(
        f"{len(remote)} in the cloud, {len(pending)} new ({size/1e6:.1f} MB), {len(skip)} skipped locally.",
        flush=True,
    )
    if mode == "plan":
        return
    if user.get("files_size_limit") and user["files_size_limit"] > 0:
        need(
            size <= user["files_size_limit"] - int(user.get("files_size") or 0),
            "Insufficient cloud storage",
        )
    if mode == "login":
        if (
            input("Enable one-way uploads for this account? [yes/N] ").strip().lower()
            != "yes"
        ):
            return
        save(TOKEN, r)
    count = 0
    for b in sorted(pending, key=lambda b: b["size"] > 48 * 1024**2):
        p = ROOT / b["path"]
        need(
            p.resolve() == p
            and p.is_relative_to(ROOT)
            and not any(x.casefold() in EXCLUDED for x in p.parts),
            "Unexpected path",
        )
        data = readbook(p)
        need(hashlib.sha256(data).hexdigest() == b["sha"], "File changed during scan")
        route = "files/" + quote(p.name, safe="")
        hdr = {"Content-Type": "application/epub+zip"}
        params = {"force_overwrite": "false"}
        if len(data) <= 48 * 1024**2:
            result = call(
                "PUT",
                route,
                token,
                data=data,
                headers=hdr,
                params=dict(params, file_md5=b["md5"]),
            )
        else:
            step = 5 * 1024**2
            params["total_size"] = len(data)
            # PocketBook's file identifier for multipart uploads, distinct from full-file checksums.
            params["fast_hash"] = hashlib.md5(
                data[:4096] + len(data).to_bytes(4, "little") + data[-4096:]
            ).hexdigest()
            for offset in range(0, len(data), step):
                chunk = data[offset : offset + step]
                result = call(
                    "PUT",
                    route,
                    token,
                    data=chunk,
                    headers=hdr,
                    params=dict(
                        params, offset=offset, chunk_md5=hashlib.md5(chunk).hexdigest()
                    ),
                )
                if offset + len(chunk) < len(data):
                    need(result["offset"] == offset + len(chunk), "Chunk not confirmed")
                    params["upload_id"] = result["upload_id"]
                if offset % (5 * step) == 0:
                    print(
                        "Chunk",
                        1 + offset // step,
                        "of",
                        1 + (len(data) - 1) // step,
                        flush=True,
                    )
        need(
            result.get("bytes") == len(data)
            and result.get("md5_hash") in (None, b["md5"]),
            "Upload not confirmed",
        )
        if count == 0:
            for delay in (0, 3, 10, 20):
                time.sleep(delay)
                check = inventory(token)
                if any(
                    x.get("md5_hash") == b["md5"]
                    or (
                        x.get("fast_hash") and x["fast_hash"] == result.get("fast_hash")
                    )
                    for x in check
                ):
                    break
            else:
                raise ValueError("First upload is not yet visible")
        ledger[b["sha"]] = b["key"]
        save(LEDGER, ledger)
        count += 1
        if count % 10 == 0:
            print(count, "uploaded", flush=True)
        time.sleep(1)
    print(count, "uploads confirmed")


if __name__ == "__main__":
    try:
        need(sys.argv[1] in ("login", "run", "plan"), "Unknown command")
        main(sys.argv[1])
    except Exception as e:
        print(str(e) if type(e) == ValueError else type(e).__name__, file=sys.stderr)
        sys.exit(1)
