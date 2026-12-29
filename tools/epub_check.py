"""Check an EPUB locally and optionally repack a readable copy."""

import argparse, io, zipfile
from pathlib import Path


def repack(source, dest=None):
    with zipfile.ZipFile(source) as book:
        if sum(f.file_size for f in book.infolist()) >= 1024**3:
            raise ValueError("Archive too large")
        if len(set(book.namelist())) != len(book.namelist()):
            raise ValueError("Duplicate paths in archive")
        for path in book.namelist():
            book.read(path)
        if book.read("mimetype").strip() != b"application/epub+zip":
            raise ValueError("Invalid EPUB media type")
        if dest is None:
            return
        buf = io.BytesIO()
        with zipfile.ZipFile(
            buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as out:
            out.writestr(
                "mimetype", book.read("mimetype"), compress_type=zipfile.ZIP_STORED
            )
            for name in book.namelist():
                if name != "mimetype":
                    out.writestr(name, book.read(name))
        with zipfile.ZipFile(buf) as check:
            if set(check.namelist()) != set(book.namelist()) or any(
                check.read(k) != book.read(k) for k in book.namelist()
            ):
                raise ValueError("Contents differ")
        with dest.open("xb") as f:
            f.write(buf.getvalue())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--repack", type=Path)
    args = parser.parse_args()
    repack(args.source, args.repack)
    print("ZIP integrity check passed")
