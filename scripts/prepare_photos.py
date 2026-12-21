"""Turn hand-sorted Unsplash downloads into the listing photo pool.

Input: a folder with three subfolders you sorted by eye:
    single_family/  townhouse/  condo/
each holding untouched Unsplash downloads (<photographer>-<photo id>-unsplash.jpg).

Output (into the portfolio repo, e.g. assets/listing-photos/):
    p01.jpg ... pNN.jpg   800px max side, EXIF (incl. GPS) stripped, numbered by type
    PROVENANCE.csv        file, type, photographer, unsplash id, source url, license
and prints the PHOTO_RANGES block to paste into src/mockgen.py.

Usage: python scripts/prepare_photos.py ~/Downloads/listing-photos-raw ~/Projects/jakekantor.io/assets/listing-photos
"""
import csv
import re
import sys
from pathlib import Path

TYPES = ("single_family", "townhouse", "condo")      # numbering order; matches mockgen.PHOTO_RANGES keys
MAX_SIDE = 800
NAME_RE = re.compile(r"^(?P<who>[a-z0-9-]+?)-(?P<id>[A-Za-z0-9_-]{11})-unsplash\.jpe?g$")
LICENSE = "Unsplash License (https://unsplash.com/license)"


def parse_name(name):
    """'dillon-kydd-2keCPb73aQY-unsplash.jpg' -> ('dillon-kydd', '2keCPb73aQY'). Anything else -> ValueError."""
    m = NAME_RE.match(name)
    if not m:
        raise ValueError(f"not an untouched Unsplash download name: {name}")
    return m["who"], m["id"]


def plan(src):
    """Sorted, numbered rows. Refuses missing/empty type folders, stray files, and duplicate photo ids."""
    src = Path(src)
    rows, seen, n = [], set(), 0
    for ptype in TYPES:
        folder = src / ptype
        files = sorted(p for p in folder.iterdir() if not p.name.startswith(".")) if folder.is_dir() else []
        if not files:
            raise ValueError(f"{folder}: missing or empty (sort photos into {', '.join(TYPES)})")
        for path in files:
            who, pid = parse_name(path.name)
            if pid in seen:
                raise ValueError(f"duplicate photo id {pid}")
            seen.add(pid)
            n += 1
            rows.append({"file": f"p{n:02d}.jpg", "type": ptype, "photographer": who, "unsplash_id": pid,
                         "source_url": f"https://unsplash.com/photos/{pid}", "license": LICENSE, "src": path})
    stray = [p.name for p in src.iterdir() if p.is_file() and not p.name.startswith(".")]
    if stray:
        raise ValueError(f"unsorted files left in {src}: {stray[:3]}")
    return rows


def photo_ranges(rows):
    """{'single_family': range(1, 15), ...} from the numbered rows (contiguous by construction)."""
    out = {}
    for ptype in TYPES:
        nums = [int(r["file"][1:3]) for r in rows if r["type"] == ptype]
        out[ptype] = range(min(nums), max(nums) + 1)
    return out


def ranges_block(ranges):
    lines = [f'    "{t}": range({r.start}, {r.stop}),' for t, r in ranges.items()]
    return "PHOTO_RANGES = {                     # photo pool in the portfolio repo: assets/listing-photos/pNN.jpg\n" \
           + "\n".join(lines) + "\n}"


def write_photo(src, dst):
    """Upright, max 800px, re-encoded without any metadata (no EXIF, no GPS)."""
    from PIL import Image, ImageOps                   # dev-only dependency; imported here so the app never needs it
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        im.save(dst, "JPEG", quality=82, progressive=True)


def main(src, dst):
    rows = plan(src)
    dst = Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for r in rows:
        write_photo(r["src"], dst / r["file"])
    with open(dst / "PROVENANCE.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["file", "type", "photographer", "unsplash_id", "source_url", "license"])
        w.writeheader()
        w.writerows({k: v for k, v in r.items() if k != "src"} for r in rows)
    print(f"wrote {len(rows)} photos + PROVENANCE.csv to {dst}\n")
    print(ranges_block(photo_ranges(rows)))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
