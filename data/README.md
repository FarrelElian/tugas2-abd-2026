# Panduan Dataset — Tugas 2 (Data Product)

Folder ini digunakan untuk menempatkan dataset yang dipakai dalam dashboard analitik.

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset besar (>100MB) langsung ke repository GitHub! File data besar harus diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** NYC TLC Trip Record Data — Yellow Taxi, Januari–Maret 2025 (+ Taxi Zone Lookup Table)
- **Sumber Data:**
  - Halaman resmi: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
  - Kamus data resmi: https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf
  - Tabel zona: https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
- **Ukuran File Mentah:** ±181 MB untuk tiga file Parquet *(laporan pihak ketiga; ganti dengan nilai `ukuran_mb` dari `python -m src.download_data --verify`)*
- **Jumlah Baris:** ±11,2 juta baris (11.198.026 menurut benchmark pihak ketiga: https://motherduck.com/learn/csv-vs-parquet-benchmark/) *(verifikasi dengan `jumlah_baris` dari perintah yang sama)*. Syarat **>1 Juta Baris terpenuhi**; syarat >500 MB tidak terpenuhi, dan tidak diperlukan karena syaratnya "atau".
- **Format File:** Parquet (data perjalanan, satu file per bulan) dan CSV (tabel zona)

---

## Instruksi Pengunduhan & Penyiapan Data

Cara utama (otomatis; mengecek ukuran dulu dan membatalkan jika total >600 MB), dijalankan dari root repo:

```bash
python -m src.download_data               # unduh yellow_tripdata_2025-01..03 + taxi_zone_lookup.csv ke data/raw/
python -m src.download_data --verify      # hitung baris & ukuran sebagai bukti syarat skala
# python -m src.download_data --with-shapefile   # (Phase 3) tambah taxi_zones.zip untuk peta
```

Cara manual (alternatif):

```bash
curl -L -o data/raw/yellow_tripdata_2025-01.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-01.parquet
curl -L -o data/raw/yellow_tripdata_2025-02.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-02.parquet
curl -L -o data/raw/yellow_tripdata_2025-03.parquet https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2025-03.parquet
curl -L -o data/raw/taxi_zone_lookup.csv https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv
```

File disimpan di `data/raw/`, yang sudah diabaikan oleh `.gitignore`.

---

## Skema Struktur Kolom Data

**A. Lapisan tabel `transaksi`** (view DuckDB yang dipakai `src/queries.py`; definisi SQL di `docs/architecture.md`, bagian 4.1):

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `timestamp` | Datetime | Waktu argo mulai (penjemputan), dari `tpep_pickup_datetime` |
| `tanggal` | Date | Tanggal penjemputan |
| `wilayah` | Utf8 | Nama zona taksi penjemputan (`Zone`, hasil join dari `PULocationID`) |
| `borough` | Utf8 | Wilayah induk zona (`Borough`) |
| `kategori` | Utf8 | Jenis pembayaran (Flex Fare, Kartu kredit, Tunai, Tanpa biaya, Sengketa, Tidak diketahui, Dibatalkan) |
| `nilai_metrik` | Float64 | Tarif waktu-jarak versi argo dalam USD (`fare_amount`) |
| `durasi_menit` | Float64 | Lama perjalanan dalam menit (turunan: pengantaran − penjemputan) |
| `trip_distance` | Float64 | Jarak perjalanan dalam mil menurut argo |
| `total_amount` | Float64 | Total tagihan penumpang (tidak termasuk tip tunai) |
| `tip_amount` | Float64 | Tip; terisi otomatis hanya untuk tip kartu kredit, tip tunai tidak tercatat |
| `passenger_count` | Float64 | Jumlah penumpang yang diisi pengemudi (bisa kosong) |

**B. Kolom data mentah penting** (`yellow_tripdata_2025-MM.parquet`, menurut kamus data resmi TLC):

| Nama Kolom | Tipe Data | Deskripsi Makna Bisnis |
|------------|:---------:|------------------------|
| `tpep_pickup_datetime` | Datetime | Waktu argo dinyalakan |
| `tpep_dropoff_datetime` | Datetime | Waktu argo dimatikan |
| `PULocationID` | Int | ID zona taksi tempat argo dinyalakan |
| `DOLocationID` | Int | ID zona taksi tempat argo dimatikan |
| `payment_type` | Int | Kode jenis pembayaran (0 Flex Fare, 1 Kartu kredit, 2 Tunai, 3 Tanpa biaya, 4 Sengketa, 5 Tidak diketahui, 6 Dibatalkan) |
| `RatecodeID` | Int | Kode tarif akhir (1 Standar, 2 JFK, 3 Newark, 4 Nassau/Westchester, 5 Negosiasi, 6 Grup, 99 Tidak diketahui) |
| `cbd_congestion_fee` | Float64 | Biaya per perjalanan untuk Congestion Relief Zone MTA, berlaku sejak 5 Januari 2025 |

Kolom lain (`VendorID`, `extra`, `mta_tax`, `tolls_amount`, dll.) dijelaskan di kamus data resmi. Tipe data pada tabel B adalah tipe logis; cek tipe sebenarnya dengan `DESCRIBE` karena TLC menyatakan skema Parquet dapat berubah.

> **Catatan:** TLC menyatakan data dikumpulkan dari vendor teknologi dan TLC tidak memberi jaminan akurasi. Lisensi/ketentuan pakai perlu diverifikasi di halaman resmi sebelum dipublikasikan.
