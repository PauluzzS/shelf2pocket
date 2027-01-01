"""Offline tests with generated EPUBs. No personal account needed."""

import base64, hashlib, json, os, sys, tempfile, time, unittest, zipfile
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
# Use the default configuration even on hosts with a live installation.
_exists = Path.exists
with patch.object(Path, "exists", lambda p: str(p) != "/etc/shelf2pocket/config.json" and _exists(p)):
    import selection as sel
import sync as s


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name).resolve()
        self.root = self.state / "books"
        self.root.mkdir()
        for mod, params in [
            (
                sel,
                dict(ROOT=self.root, STATE=self.state, EXCLUDED={"excluded"}),
            ),
            (
                s,
                dict(
                    CONFIG_PATH=Path(__file__),
                    ROOT=self.root,
                    STATE=self.state,
                    LEDGER=self.state / "sent.json",
                    TOKEN=self.state / "session.json",
                    EXCLUDED_KEYS=set(),
                    EXCLUDED={"excluded"},
                ),
            ),
        ]:
            ctx = patch.multiple(mod, **params)
            ctx.start()
            self.addCleanup(ctx.stop)
        network = patch.object(
            s.session, "request", side_effect=AssertionError("unexpected network")
        )
        network.start()
        self.addCleanup(network.stop)

    def book(self, name="a.epub", title="Test", author="Example", missing=False):
        p = self.root / name
        p.parent.mkdir(exist_ok=True, parents=True)
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("mimetype", "application/epub+zip")
            z.writestr(
                "META-INF/container.xml",
                '<container><rootfile full-path="book.opf"/></container>',
            )
            z.writestr(
                "book.opf",
                f'<package><metadata><title>{title}</title><creator>{author}</creator></metadata><manifest><item id="one" href="one.xhtml"/></manifest><spine><itemref idref="one"/></spine></package>',
            )
            if not missing:
                z.writestr("one.xhtml", "<html><body>Text</body></html>")
        os.utime(p, (1, 1))
        return p

    def test_selection(self):
        p = self.book()
        self.book("Excluded/sub/b.epub", "Other")
        self.book("second.epub", author="Another")
        self.book("same.epub", title="Test!")
        self.book("missing.epub", missing=True)
        (self.root / "link.epub").symlink_to(p)
        self.book("fresh.epub").touch()
        a, skip = sel.scan()
        self.assertEqual((len(a), len(skip)), (2, 3))
        self.assertEqual(sel.scan(), (a, skip))

    def test_archive(self):
        p = self.book()
        p.write_bytes(p.read_bytes().replace(b"Text", b"Test"))
        os.utime(p, (1, 1))
        self.assertEqual(sel.scan()[1][0][1], "CRC")

    def test_duplicate(self):
        p = self.book()
        q = self.root / "copy.epub"
        q.write_bytes(p.read_bytes())
        os.utime(q, (1, 1))
        self.assertEqual(sel.scan()[1], [("copy.epub", "identical")])

    def test_pagination(self):
        pages = [
            {"total": len(ids), "items": [{"id": i} for i in ids]}
            for ids in [range(100), range(100, 126), []]
        ]
        with patch.object(s, "call", side_effect=pages) as fetch:
            self.assertEqual(len(s.inventory("fake")), 126)
            self.assertEqual(
                [c.kwargs["params"]["offset"] for c in fetch.call_args_list],
                [0, 100, 126],
            )

    def test_repeated_page(self):
        with patch.object(s, "call", return_value={"items": [{"id": "one"}]}):
            with self.assertRaises(ValueError):
                s.inventory("fake")

    def test_remote_duplicates(self):
        b = sel.inspect(self.book())
        for r in [
            {"path": "/a.epub"},
            {"title": "TEST", "metadata": {"authors": "Example"}},
            {"md5_hash": b["md5"]},
            {"bytes": b["size"]},
        ]:
            self.assertEqual(s.plan([b], [r], {}), [])
        self.assertEqual(s.plan([b], [], {b["sha"]: b["key"]}), [])
        self.assertEqual(s.plan([b], [], {}), [b])
        with patch.object(s, "EXCLUDED_KEYS", {b["key"]}):
            self.assertEqual(s.plan([b], [], {}), [])

    def test_renewal_uses_previous_bearer_and_rotates_session(self):
        expired = dict(id="7", access="old", refresh="previous", until=0)
        s.save(s.TOKEN, expired)

        def response(data):
            reply = Mock(status_code=200)
            reply.json.return_value = data
            return reply

        renewed = dict(access_token="new", refresh_token="next", expires_in=3600)
        replies = [response(renewed), response({"user_id": 7}), response({"items": []})]
        with patch.object(s.session, "request", side_effect=replies) as request:
            s.run_locked("plan")

        renew, user, books = request.call_args_list
        self.assertEqual(renew.args, ("POST", s.BASE + "auth/renew-token"))
        self.assertEqual(renew.kwargs["headers"].get("Authorization"), "Bearer old")
        self.assertEqual(
            renew.kwargs["json"],
            {"grant_type": "refresh_token", "refresh_token": "previous"},
        )
        for call, route in [(user, "user"), (books, "books")]:
            self.assertEqual(call.args, ("GET", s.BASE + route))
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer new")
        saved = json.loads(s.TOKEN.read_text())
        self.assertEqual((saved["id"], saved["access"], saved["refresh"]), ("7", "new", "next"))
        self.assertGreater(saved["until"], time.time())

    def test_rejected_renewal_preserves_session(self):
        expired = dict(id="7", access="old", refresh="previous", until=0)
        s.save(s.TOKEN, expired)
        with patch.object(s.session, "request", return_value=Mock(status_code=401)) as request:
            with self.assertRaisesRegex(ValueError, "^PocketBook HTTP 401 auth$"):
                s.run_locked("run")
        request.assert_called_once()
        self.assertEqual(json.loads(s.TOKEN.read_text()), expired)

    def test_upload_and_repeat(self):
        self.book()
        s.save(s.TOKEN, dict(access="fake", id="7", until=time.time() + 3600))
        remote = []

        def api(method, route, token, **kw):
            if route == "user":
                return {"user_id": 7}
            if route == "books":
                return {"items": remote[kw["params"]["offset"] :]}
            self.assertEqual((method, route), ("PUT", "files/a.epub"))
            self.assertEqual(kw["params"]["force_overwrite"], "false")
            data = kw["data"]
            remote.append(
                dict(
                    id="1",
                    bytes=len(data),
                    md5_hash=base64.b64encode(hashlib.md5(data).digest()).decode(),
                )
            )
            return remote[-1]

        old = os.umask(0o077)
        self.addCleanup(os.umask, old)
        with patch.object(s, "call", side_effect=api), patch.object(s.time, "sleep"):
            s.main("plan")
            self.assertFalse(remote)
            s.main("run")
            s.main("run")
            self.assertEqual(len(remote), 1)

    def test_repack(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from epub_check import repack

        p = self.book()
        data = p.read_bytes()
        dest = self.state / "new.epub"
        repack(p, dest)
        with self.assertRaises(FileExistsError):
            repack(p, dest)
        self.assertEqual(p.read_bytes(), data)
        with zipfile.ZipFile(dest) as z:
            self.assertIsNone(z.testzip())

    def test_english_link_confirmation(self):
        session = dict(access="fake", id="7", until=time.time() + 3600)
        with patch.object(s, "login", return_value=session), patch.object(
            s, "call", return_value={"user_id": 7}
        ), patch.object(s, "inventory", return_value=[]), patch(
            "builtins.input", side_effect=["no", "yes"]
        ):
            s.run_locked("login")
            self.assertFalse(s.TOKEN.exists())
            s.run_locked("login")
            self.assertEqual(json.loads(s.TOKEN.read_text()), session)
