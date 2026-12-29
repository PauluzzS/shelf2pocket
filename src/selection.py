import os, re, hashlib, base64, json, time, zipfile, io, posixpath, unicodedata
from pathlib import Path
from urllib.parse import unquote
from lxml import etree as ET

CONFIG_PATH = Path("/etc/shelf2pocket/config.json")
CONFIG = (
    json.loads(CONFIG_PATH.read_text())
    if CONFIG_PATH.exists()
    else {"books": "/srv/books", "exclude_directories": ["Excluded"]}
)
ROOT = Path(CONFIG["books"])
if "exclude_directories" not in CONFIG:
    raise ValueError("Set exclude_directories explicitly before scanning. Use [] for no exclusions.")
EXCLUDED = {x.casefold() for x in CONFIG["exclude_directories"]}
EXCLUDED_KEYS = set(CONFIG.get("exclude_keys", []))
STATE = Path("/var/lib/shelf2pocket")


def norm(v):
    return "".join(
        x for x in unicodedata.normalize("NFKD", v or "").casefold() if x.isalnum()
    )


def key(title, author):
    return norm(title) + "|" + norm(author)


def xml(b):
    return ET.fromstring(
        b, ET.XMLParser(no_network=True, resolve_entities=False, load_dtd=False)
    )


def need(condition, message):
    if not condition:
        raise ValueError(message)


def readbook(p):
    with open(
        p, "rb", opener=lambda path, flags: os.open(path, flags | os.O_NOFOLLOW)
    ) as f:
        st = os.fstat(f.fileno())
        need(
            time.time() - st.st_mtime > 300 and 0 < st.st_size <= 512 * 1024**2,
            "recent, empty or too large",
        )
        data = f.read(st.st_size + 1)
        need(
            len(data) == st.st_size
            and st.st_mtime_ns == os.fstat(f.fileno()).st_mtime_ns,
            "changing",
        )
    return data


def inspect(p):
    data = readbook(p)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(sum(x.file_size for x in z.infolist()) < 1024**3, "archive size")
        need(z.testzip() is None, "CRC")
        need(z.read("mimetype").strip() == b"application/epub+zip", "mimetype")
        opf = (
            xml(z.read("META-INF/container.xml"))
            .find(".//{*}rootfile")
            .get("full-path")
        )
        doc = xml(z.read(opf))
        title = (doc.findtext(".//{*}title") or "").strip()
        author = (doc.findtext(".//{*}creator") or "").strip()
        need(norm(title), "missing metadata")
        items = {}
        for el in doc.findall("./{*}manifest/{*}item"):
            path = posixpath.normpath(
                posixpath.join(
                    posixpath.dirname(opf), unquote(el.get("href").split("#")[0])
                )
            )
            need(path in z.NameToInfo, "missing resource")
            items[el.get("id")] = path
        spine = doc.findall("./{*}spine/{*}itemref")
        need(spine, "no spine")
        for el in spine:
            name = items[el.get("idref")]
            chunk = z.read(name)
            need(chunk.strip(), "empty chapter")
            if name.lower().endswith((".xhtml", ".html", ".htm")):
                need(xml(chunk).find(".//{*}body") is not None, "missing body")
    return dict(
        path=str(p.relative_to(ROOT)),
        size=len(data),
        title=title,
        author=author,
        key=key(title, author),
        sha=hashlib.sha256(data).hexdigest(),
        md5=base64.b64encode(hashlib.md5(data).digest()).decode(),
    )


def scan():
    seen = set()
    keys = set()
    names = set()
    good = []
    skip = []
    need(
        ROOT.is_dir()
        and ROOT.resolve() == ROOT
        and ROOT != Path("/")
        and os.access(ROOT, os.R_OK | os.X_OK),
        "Check the source directory and read permissions",
    )
    cp = STATE / "cache.json"
    cached = json.loads(cp.read_text()) if cp.exists() else {}
    updated = {}
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(
            d
            for d in dirs
            if not d.startswith(".")
            and d.casefold() not in EXCLUDED
            and not (Path(base) / d).is_symlink()
        )
        for name in sorted(files, key=lambda n: (" - copy." in n.lower(), n)):
            p = Path(base) / name
            if (
                name.startswith(".")
                or p.suffix.lower() != ".epub"
                or p.is_symlink()
                or not p.is_file()
            ):
                continue
            try:
                st = p.stat()
                stamp = str((st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
                hit = cached.get(str(p))
                b = hit[1] if hit and hit[0] == stamp else inspect(p)
                updated[str(p)] = [stamp, b]
                need(b["sha"] not in seen, "identical")
                need(b["key"] not in keys, "same title and author")
                need(name.casefold() not in names, "same name")
                seen.add(b["sha"])
                keys.add(b["key"])
                names.add(name.casefold())
                good.append(b)
            except Exception as e:
                skip.append(
                    (
                        str(p.relative_to(ROOT)),
                        str(e)[:100] if type(e) == ValueError else type(e).__name__,
                    )
                )
    save(cp, updated)
    return good, skip


def save(path, value):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=1))
    temp.replace(path)


if __name__ == "__main__":
    os.umask(0o077)
    good, skip = scan()
    save(STATE / "selection.json", dict(books=good, skipped=skip))
    print(len(good), sum(b["size"] for b in good), len(skip))
    for p, r in skip:
        print(Path(p).name[:60], r)
