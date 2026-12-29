"""Offline tests with generated EPUBs. No personal account needed."""

import base64, hashlib, json, os, sys, tempfile, time, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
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
