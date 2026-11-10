"""Khởi tạo dữ liệu M0 từ fixtures; không cần Kaggle hoặc API mô hình."""

import csv
import json
import sqlite3
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.generate_demo_accounts import generate_accounts
from scripts.generate_demo_fixtures import generate_fixtures
from scripts.ingest_dataset import compute_file_sha256, init_database

DATA_DIR = ROOT / "data"
FIXTURES_DIR = DATA_DIR / "fixtures"
MANIFEST_PATH = FIXTURES_DIR / "fixture-manifest.json"
DEFAULT_FIXTURES_DB = DATA_DIR / "processed" / "fixtures_dataset.db"


def init_fixtures_database(
    db_path: Path = DEFAULT_FIXTURES_DB, fixtures_dir: Path = FIXTURES_DIR
) -> dict:
    """Lưu dữ liệu sinh trong thư mục cha của thư mục chứa db_path."""
    manifest_file = fixtures_dir / "fixture-manifest.json"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    tables = (
        "categories",
        "customers",
        "sellers",
        "products",
        "orders",
        "order_items",
        "order_payments",
        "order_reviews",
    )
    entries = {entry["filename"]: entry for entry in manifest["files"]}
    if set(entries) != {f"{table}.csv" for table in tables}:
        raise ValueError("Bản kê fixtures phải chứa đúng tám bảng")
    for entry in entries.values():
        path = fixtures_dir / entry["filename"]
        if compute_file_sha256(path) != entry["sha256"]:
            raise ValueError(f"Tệp fixture bị thay đổi: {path.name}")

    loaded_counts = {}
    with closing(sqlite3.connect(":memory:")) as conn:
        init_database(conn)
        for table in tables:
            with (fixtures_dir / f"{table}.csv").open(
                encoding="utf-8", newline=""
            ) as f:
                reader = csv.reader(f)
                headers = next(reader)
                expected = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
                if headers != expected:
                    raise ValueError(f"Tiêu đề fixtures sai: {table}")
                rows = list(reader)
            if len(rows) != entries[f"{table}.csv"]["rows"]:
                raise ValueError(f"Số dòng fixtures sai: {table}")
            placeholders = ",".join("?" for _ in headers)
            conn.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)
            loaded_counts[table] = len(rows)
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Fixtures còn tham chiếu không hợp lệ")
        conn.execute(
            "INSERT INTO dataset_release VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                "release_fixtures_v1",
                manifest["dataset_name"],
                manifest["version"],
                "CC BY-NC-SA 4.0",
                datetime.now(UTC).isoformat(),
                compute_file_sha256(manifest_file),
                json.dumps({"loaded_tables": loaded_counts}),
            ),
        )
        conn.commit()
        db_path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".fixtures-", dir=db_path.parent) as temp:
            staged = Path(temp) / db_path.name
            with closing(sqlite3.connect(staged)) as target:
                conn.backup(target)
            staged.replace(db_path)

    output_dir = db_path.parent.parent
    corpus_file = output_dir / "policies" / "policy_corpus.json"
    if not corpus_file.exists():
        corpus_file = ROOT / "data" / "policies" / "policy_corpus.json"
    if corpus_file.exists():
        with corpus_file.open(encoding="utf-8") as f:
            corpus = json.load(f)
    else:
        corpus = {"total_clauses": 0}
    accounts = generate_accounts(fixtures_dir, output_dir / "demo" / "accounts.json")
    scenarios = generate_fixtures(
        output_dir / "processed" / "order_care_demo.db",
        output_dir / "demo",
        fixtures_dir,
    )
    return {
        "status": "fixtures_initialized",
        "db_path": str(db_path),
        "loaded_tables": loaded_counts,
        "total_fixture_orders": loaded_counts["orders"],
        "policy_clauses_count": corpus["total_clauses"],
        "accounts_count": len(accounts["accounts"]),
        **scenarios,
    }


def main():
    print(json.dumps(init_fixtures_database(), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
