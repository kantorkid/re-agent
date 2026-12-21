import csv

import pytest

from scripts import prepare_photos as pp


def touch(folder, *names):
    folder.mkdir(parents=True, exist_ok=True)
    for n in names:
        (folder / n).write_bytes(b"")


def sorted_tree(tmp_path):
    touch(tmp_path / "single_family", "dillon-kydd-2keCPb73aQY-unsplash.jpg", "johnson-U6Q6zVDgmSs-unsplash.jpg")
    touch(tmp_path / "townhouse", "roger-starnes-sr-JxGZFKPx5n0-unsplash.jpg")
    touch(tmp_path / "condo", "vu-anh-TiVPTYCG_3E-unsplash.jpg", ".DS_Store")
    return tmp_path


@pytest.mark.parametrize("name, who, pid", [
    ("dillon-kydd-2keCPb73aQY-unsplash.jpg", "dillon-kydd", "2keCPb73aQY"),
    ("johnson-U6Q6zVDgmSs-unsplash.jpg", "johnson", "U6Q6zVDgmSs"),
    ("roger-starnes-sr-JxGZFKPx5n0-unsplash.jpg", "roger-starnes-sr", "JxGZFKPx5n0"),
    ("stacie-ong-iwgPK6SyM_c-unsplash.jpg", "stacie-ong", "iwgPK6SyM_c"),
])
def test_parses_unsplash_names(name, who, pid):
    assert pp.parse_name(name) == (who, pid)


@pytest.mark.parametrize("name", ["IMG_1234.jpg", "house.jpg", "zillow-abc-photo.jpg", "x-short-unsplash.jpg"])
def test_rejects_anything_without_provenance(name):
    with pytest.raises(ValueError, match="Unsplash"):
        pp.parse_name(name)


def test_numbers_by_type_in_order_and_ranges_follow(tmp_path):
    rows = pp.plan(sorted_tree(tmp_path))
    assert [(r["file"], r["type"]) for r in rows] == [
        ("p01.jpg", "single_family"), ("p02.jpg", "single_family"), ("p03.jpg", "townhouse"), ("p04.jpg", "condo")]
    assert rows[0]["source_url"] == "https://unsplash.com/photos/2keCPb73aQY"
    assert pp.photo_ranges(rows) == {"single_family": range(1, 3), "townhouse": range(3, 4), "condo": range(4, 5)}


def test_refuses_empty_type_folder(tmp_path):
    sorted_tree(tmp_path)
    for f in (tmp_path / "condo").iterdir():
        f.unlink()
    with pytest.raises(ValueError, match="condo"):
        pp.plan(tmp_path)


def test_refuses_unsorted_leftovers(tmp_path):
    sorted_tree(tmp_path)
    touch(tmp_path, "ian-macdonald-pmqTJDVbKdM-unsplash.jpg")
    with pytest.raises(ValueError, match="unsorted"):
        pp.plan(tmp_path)


def test_refuses_same_photo_twice(tmp_path):
    sorted_tree(tmp_path)
    touch(tmp_path / "condo", "johnson-U6Q6zVDgmSs-unsplash.jpg")
    with pytest.raises(ValueError, match="duplicate"):
        pp.plan(tmp_path)


def test_output_is_small_and_has_no_metadata(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    src, dst = tmp_path / "in.jpg", tmp_path / "out.jpg"
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"                      # Make
    exif[0x8825] = {1: "N", 2: (36.0, 50.0, 0.0)}    # GPS
    Image.new("RGB", (4000, 3000), "gray").save(src, exif=exif)
    pp.write_photo(src, dst)
    with Image.open(dst) as out:
        assert max(out.size) == 800 and out.size == (800, 600)
        assert len(out.getexif()) == 0 and "exif" not in out.info


def test_main_writes_provenance_csv(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pp, "write_photo", lambda s, d: d.write_bytes(b"jpg"))
    pp.main(sorted_tree(tmp_path / "raw"), tmp_path / "out")
    rows = list(csv.DictReader(open(tmp_path / "out" / "PROVENANCE.csv")))
    assert [r["file"] for r in rows] == ["p01.jpg", "p02.jpg", "p03.jpg", "p04.jpg"]
    assert all(r["license"].startswith("Unsplash License") and r["photographer"] for r in rows)
    assert '"condo": range(4, 5),' in capsys.readouterr().out
