# Checking and recovering EPUB files

Work on a copy outside the watched directory. Leave files used by other applications in their original location. Automatic sync never rewrites local books.

## Check or repack a readable archive

Run these commands from the project directory using the virtual environment described in the README.

```sh
.venv/bin/python tools/epub_check.py "/path/to/book.epub"
.venv/bin/python tools/epub_check.py "/path/to/book.epub" --repack "/path/to/copy.epub"
```

The first command reads every ZIP entry and checks the EPUB media type. The second stores the media type first and uncompressed, repacks the other entries and compares their uncompressed bytes with the original. It refuses to overwrite an existing destination. Open the copy in a reader before moving it into the watched directory.

## When repacking is insufficient

- **Incomplete download.** Missing text cannot be recovered from empty blocks. Use a complete copy you are authorized to access.
- **Truncated archive.** Check the size and CRC of each recovered entry. Create a reading copy only if all chapters are present. Navigation, styling and illustrations may require manual work.
- **Broken references.** Check relative paths from the OPF package document and from individual chapters. Mark missing illustrations in the reading copy.
- **Damaged cloud copy.** Check the reading position and notes before replacing anything. Duplicate detection may suppress another upload with the same title. Automatic sync never replaces or removes a cloud book.

The tool does not include repairs specific to individual editions. A valid ZIP can still have broken links or missing text.
