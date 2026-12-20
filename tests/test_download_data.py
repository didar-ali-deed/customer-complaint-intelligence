import importlib
import json
import zipfile


def test_download_data_reextracts_modified_cached_csv(tmp_path, monkeypatch):
    downloader = importlib.import_module("src.download_data")
    archive_path = tmp_path / "complaints.csv.zip"
    csv_path = tmp_path / "complaints.csv"
    metadata_path = tmp_path / "source_metadata.json"
    expected = b"Complaint ID,Product\n123,Checking account\n"

    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("complaints.csv", expected)

    monkeypatch.setattr(downloader, "RAW_ARCHIVE", archive_path)
    monkeypatch.setattr(downloader, "RAW_CSV", csv_path)
    monkeypatch.setattr(downloader, "METADATA", metadata_path)

    downloader.download_data()
    assert csv_path.read_bytes() == expected

    # Same-size local corruption must not be mistaken for a valid cached extraction.
    csv_path.write_bytes(b"X" * len(expected))
    downloader.download_data()

    assert csv_path.read_bytes() == expected
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata["sha256"] == downloader.sha256_file(csv_path)
