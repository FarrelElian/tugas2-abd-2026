"""Unduh dataset NYC TLC Yellow Taxi (Parquet bulanan) dan tabel zona ke data/raw/.

Contoh pemakaian dari root repo:
    python -m src.download_data                 # unduh Jan-Mar 2025 + tabel zona
    python -m src.download_data --verify        # hitung baris & ukuran sebagai bukti syarat skala
    python -m src.download_data --with-shapefile
"""
import argparse
import sys
import urllib.request
from pathlib import Path

import duckdb

BASE_URL = "https://d37ci6vzurychx.cloudfront.net"
DEFAULT_MONTHS = ["2025-01", "2025-02", "2025-03"]
RAW_DIR = Path("data/raw")
MIN_ROWS = 1_000_000
MIN_SIZE_MB = 500


def remote_size(url: str) -> int:
    """Ukuran file di server (byte) lewat permintaan HEAD."""
    req = urllib.request.Request(url, method="HEAD")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return int(resp.headers.get("Content-Length", 0))


def download(url: str, dest: Path, size: int) -> None:
    """Unduh file dengan dukungan melanjutkan unduhan yang terputus."""
    done = dest.stat().st_size if dest.exists() else 0
    if size and done >= size:
        print(f"Sudah lengkap: {dest.name}")
        return
    headers = {"Range": f"bytes={done}-"} if done else {}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        resumed = resp.status == 206
        got = done if resumed else 0
        with open(dest, "ab" if resumed else "wb") as f:
            while chunk := resp.read(1 << 20):
                f.write(chunk)
                got += len(chunk)
                print(f"\r{dest.name}: {got / 1e6:.1f} / {size / 1e6:.1f} MB", end="")
    print()


def verify(raw_dir: Path) -> dict:
    """Hitung jumlah baris dan ukuran file mentah, lalu bandingkan dengan syarat skala."""
    files = sorted(raw_dir.glob("yellow_tripdata_*.parquet"))
    if not files:
        sys.exit("Belum ada file Parquet di data/raw/. Jalankan: python -m src.download_data")
    pattern = (raw_dir / "yellow_tripdata_*.parquet").as_posix()
    con = duckdb.connect()
    rows = con.execute(
        f"SELECT count(*) FROM read_parquet('{pattern}', union_by_name=true)"
    ).fetchone()[0]
    size_mb = sum(f.stat().st_size for f in files) / 1e6
    hasil = {
        "jumlah_file": len(files),
        "jumlah_baris": rows,
        "ukuran_mb": round(size_mb, 1),
        "memenuhi_1_juta_baris": rows > MIN_ROWS,
        "memenuhi_500_mb": size_mb > MIN_SIZE_MB,
    }
    for kunci, nilai in hasil.items():
        print(f"{kunci}: {nilai}")
    return hasil


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--months", nargs="+", default=DEFAULT_MONTHS, help="bulan format YYYY-MM")
    parser.add_argument("--max-mb", type=float, default=600, help="batas total unduhan (MB)")
    parser.add_argument("--base-url", default=BASE_URL)
    parser.add_argument("--with-shapefile", action="store_true", help="unduh juga taxi_zones.zip (peta)")
    parser.add_argument("--verify", action="store_true", help="hanya verifikasi file yang sudah ada")
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if args.verify:
        verify(RAW_DIR)
        return

    items = [(f"trip-data/yellow_tripdata_{m}.parquet", f"yellow_tripdata_{m}.parquet") for m in args.months]
    items.append(("misc/taxi_zone_lookup.csv", "taxi_zone_lookup.csv"))
    if args.with_shapefile:
        items.append(("misc/taxi_zones.zip", "taxi_zones.zip"))

    plan = [(f"{args.base_url}/{path}", RAW_DIR / name, remote_size(f"{args.base_url}/{path}")) for path, name in items]
    total_mb = sum(size for _, _, size in plan) / 1e6
    print(f"Total {len(plan)} file: {total_mb:.1f} MB (batas {args.max_mb} MB)")
    if total_mb > args.max_mb:
        sys.exit("DIBATALKAN: melebihi batas ukuran. Kurangi --months atau naikkan --max-mb.")

    for url, dest, size in plan:
        download(url, dest, size)
    print("Selesai. Jalankan: python -m src.download_data --verify")


if __name__ == "__main__":
    main()
