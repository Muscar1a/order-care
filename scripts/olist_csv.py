"""Đọc CSV Olist có đối chiếu bản kê; không sửa dữ liệu nguồn."""

import csv
import hashlib


def verified_rows(data_dir, entry):
    path = data_dir / entry["path"]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != entry["sha256"]:
        raise ValueError(f"Nội dung nguồn khác bản kê: {path.name}")
    count = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != entry["columns"]:
            raise ValueError(f"Tiêu đề khác bản kê: {path.name}")
        for count, row in enumerate(reader, start=1):
            if None in row or None in row.values():
                raise ValueError(f"Sai số cột: {path.name}, bản ghi {count}")
            yield row
    if count != entry["rows_excluding_header"]:
        raise ValueError(f"Số dòng khác bản kê: {path.name}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Nguồn đổi trong lúc đối chiếu: {path.name}")
