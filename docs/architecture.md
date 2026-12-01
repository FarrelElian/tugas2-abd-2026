# Dokumen Arsitektur & Pitch Proposal Produk Data (Phase 1)

**Mata Kuliah:** Analisis Big Data  
**Target Check-in:** Pertemuan 10 (Diumumkan Pertemuan 8, repositori dibagikan Pertemuan 9)  
**Nama Tim:** [Tuliskan Nama Tim]  
**Topik / Judul Produk Data:** Dashboard Analitik Perjalanan Taksi Kuning New York City (NYC TLC Yellow Taxi, Januari–Maret 2025)  

---

## 1. Problem Statement & Sasaran Pengguna (The Pitch)

### 1.1 Latar Belakang Masalah
Taksi kuning New York City mencatat jutaan perjalanan setiap bulan. Pola permintaan dan tarif berubah menurut jam, hari, dan zona, sehingga pertanyaan seperti "di zona mana dan pada jam berapa permintaan memuncak?" atau "zona mana yang tarifnya paling tinggi?" tidak bisa dijawab dengan membaca tabel mentah. Sejak 5 Januari 2025, perjalanan yang melewati Congestion Relief Zone juga dikenai biaya tambahan yang tercatat pada kolom `cbd_congestion_fee` (kamus data resmi TLC), sehingga data 2025 memuat dimensi analisis baru.

Dashboard interaktif diperlukan karena pertanyaan analis berubah-ubah (rentang tanggal, zona, jenis pembayaran) dan data tiga bulan berisi ±11,2 juta baris yang tidak mungkin dimuat langsung ke aplikasi web. Dashboard hanya menampilkan hasil agregasi cepat dari mesin kueri.

### 1.2 Target Pengguna (Target Audience)
- Analis operasional / perencana armada taksi yang memantau permintaan dan tarif.
- Peneliti dan mahasiswa transportasi perkotaan yang membutuhkan eksplorasi data perjalanan skala besar.
- Masyarakat umum yang ingin memahami pola perjalanan taksi kota.

### 1.3 Nilai Tambah & Wawasan Utama
Setelah berinteraksi dengan dashboard, pengguna dapat:
1. Mengetahui jam dan zona dengan permintaan tertinggi, serta hari dengan volume perjalanan tidak biasa (pencilan).
2. Membandingkan tarif dan jumlah perjalanan antarzona dan antarborough pada peta.
3. Melihat komposisi jenis pembayaran dan proporsi perjalanan yang dikenai biaya zona kemacetan.
4. Membandingkan pola antarbulan (Januari, Februari, Maret 2025).

**Batasan klaim:** data hanya mencakup taksi kuning (layanan *for-hire* berukuran besar seperti Uber/Lyft dilaporkan TLC pada dataset terpisah) selama tiga bulan, sehingga tidak mewakili seluruh mobilitas NYC dan tidak cukup untuk klaim musiman. TLC menyatakan tidak memberi jaminan akurasi atas data yang disediakan vendor.

---

## 2. Sumber Dataset & Skala Data

| Parameter | Keterangan |
|-----------|------------|
| **Nama Dataset** | NYC TLC Trip Record Data — Yellow Taxi (Parquet bulanan) + Taxi Zone Lookup Table |
| **Sumber Resmi** | Halaman data: https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page · Kamus data: https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf · Tabel zona: https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv · Shapefile zona: https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip |
| **Format Awal** | Parquet (perjalanan, satu file per bulan) dan CSV (tabel zona) |
| **Ukuran Data** | **±11,2 juta baris** untuk Jan–Mar 2025 (11.198.026 menurut benchmark pihak ketiga: https://motherduck.com/learn/csv-vs-parquet-benchmark/) dan ±181 MB (laporan pihak ketiga: https://tiagoadrianunes.github.io/databricks-ingestion-lakehouse). Memenuhi syarat **>1 Juta Baris**; syarat >500 MB tidak terpenuhi dan tidak diperlukan karena syaratnya "atau". Bukti dari file yang diunduh sendiri: `python -m src.download_data --verify` |
| **Dimensi Waktu / Temporal** | 1 Januari – 31 Maret 2025; setiap baris adalah satu perjalanan dengan cap waktu penjemputan dan pengantaran (presisi detik). File TLC dapat memuat tanggal di luar bulannya, sehingga data difilter ke rentang ini |
| **Fitur / Kolom Kunci** | `tpep_pickup_datetime`, `tpep_dropoff_datetime`, `PULocationID`/`DOLocationID` (ID zona; nama zona dari tabel zona), `payment_type`, `trip_distance`, `fare_amount`, `total_amount`, `tip_amount`, `passenger_count`, `cbd_congestion_fee`; kolom turunan `durasi_menit` |

**Pemetaan ke skema template** (`timestamp`, `wilayah`, `kategori`, `nilai_metrik`) agar `src/queries.py` bawaan dapat dipakai tanpa diubah:

| Kolom template | Sumber di dataset TLC |
|---|---|
| `timestamp` / `tanggal` | `tpep_pickup_datetime` / tanggalnya |
| `wilayah` | `Zone` dari tabel zona, di-join lewat `PULocationID` (borough: `Borough`) |
| `kategori` | `payment_type` diterjemahkan ke label teks (0 Flex Fare, 1 Kartu kredit, 2 Tunai, 3 Tanpa biaya, 4 Sengketa, 5 Tidak diketahui, 6 Dibatalkan — sesuai kamus data resmi) |
| `nilai_metrik` | `fare_amount` (tarif waktu-jarak, USD); metrik lain: `durasi_menit`, `trip_distance`, `total_amount` |

Lisensi/ketentuan pakai: **perlu diverifikasi** pada halaman resmi TLC sebelum dipublikasikan.

---

## 3. Diagram Arsitektur Data & Aliran Informasi

Gambarkan alur bagaimana data mengalir dari disk mentah hingga ke antarmuka pengguna:

```mermaid
flowchart TD
    A["NYC TLC Yellow Taxi: Parquet bulanan, ±11,2 juta baris (Jan–Mar 2025) + tabel zona CSV"] --> B["DuckDB in-process: view transaksi (filter, join zona, label kategori)"]
    B -->|"Filter & agregasi cepat (harian x zona x pembayaran)"| C["Polars: moving average, deteksi pencilan IQR, pivot"]
    C -->|"Hasil ringkas terstruktur"| D["Streamlit caching layer: st.cache_data"]
    D --> E["Kontrol UI: sidebar zona/borough, date picker, jenis pembayaran"]
    E --> F["Plotly Express: tren, box plot, choropleth zona"]
    F --> G["HuggingFace Spaces: web app live (Docker)"]
```

---

## 4. Rencana Pemrosesan Data & Strategi Caching

### 4.1 Peran DuckDB (SQL Engine)
- **Pembacaan:** DuckDB membaca langsung file Parquet bulanan lewat pola `read_parquet('data/raw/yellow_tripdata_2025-*.parquet', union_by_name=true)`. Satu file per bulan berfungsi sebagai partisi temporal alami; `union_by_name` menangani kemungkinan perbedaan skema antarbulan (TLC menyatakan skema Parquet dapat distandarkan di kemudian hari). Data tidak disalin ke memori.
- **Lapisan tabel `transaksi`:** satu *view* yang menyamakan nama kolom dengan template (rancangan; sudah diuji pada data sintetis dengan skema yang sama, belum pada file asli):

```sql
CREATE OR REPLACE VIEW transaksi AS
SELECT
    t.tpep_pickup_datetime                       AS "timestamp",
    CAST(t.tpep_pickup_datetime AS DATE)         AS tanggal,
    z.Zone                                       AS wilayah,
    z.Borough                                    AS borough,
    CASE t.payment_type
        WHEN 0 THEN 'Flex Fare' WHEN 1 THEN 'Kartu kredit' WHEN 2 THEN 'Tunai'
        WHEN 3 THEN 'Tanpa biaya' WHEN 4 THEN 'Sengketa' WHEN 5 THEN 'Tidak diketahui'
        WHEN 6 THEN 'Dibatalkan' ELSE 'Lainnya' END AS kategori,
    t.fare_amount                                AS nilai_metrik,
    date_diff('second', t.tpep_pickup_datetime, t.tpep_dropoff_datetime) / 60.0 AS durasi_menit,
    t.trip_distance, t.total_amount, t.tip_amount, t.passenger_count
FROM read_parquet('data/raw/yellow_tripdata_2025-*.parquet', union_by_name = true) t
LEFT JOIN read_csv('data/raw/taxi_zone_lookup.csv') z ON t.PULocationID = z.LocationID
WHERE t.tpep_pickup_datetime >= TIMESTAMP '2025-01-01'
  AND t.tpep_pickup_datetime <  TIMESTAMP '2025-04-01'
  AND date_diff('second', t.tpep_pickup_datetime, t.tpep_dropoff_datetime) BETWEEN 60 AND 10800
  AND t.trip_distance > 0 AND t.trip_distance < 100
  AND t.fare_amount > 0 AND t.fare_amount < 500;
```

- **Operasi berat yang didelegasikan ke DuckDB:** `SUMMARIZE` untuk profil kolom, agregasi harian/per jam/per zona/per jenis pembayaran (`GROUP BY`), window function (mis. total berjalan) dan penghitungan Top-N, semuanya lewat fungsi di `src/queries.py`. Dengan Parquet, DuckDB hanya membaca kolom yang dibutuhkan kueri.
- Ambang pembersihan (durasi 1–180 menit, jarak <100 mil, tarif <500 USD) adalah **asumsi awal** yang harus dibenarkan lewat EDA pada Phase 2.

### 4.2 Peran Polars (Transformasi Data)
- Hasil kueri DuckDB dikonversi ke Polars DataFrame (`_execute_to_polars`).
- `hitung_moving_average_polars` untuk rata-rata bergerak 7 hari, dan `deteksi_anomali_iqr_polars` untuk hari/zona pencilan.
- Pivot jam × hari untuk peta panas permintaan, penyaringan hasil dengan `is_in` pada filter sidebar, dan pembacaan lazy file agregat dengan `load_parquet_aman`.

### 4.3 Strategi Optimasi Memori & Caching Streamlit
- **Data mentah tidak pernah dimuat ke Streamlit.** Kubus agregat ringan (harian × zona × jenis pembayaran) dibangun sekali oleh DuckDB, dibungkus `@st.cache_data`, lalu disaring oleh Polars sesuai widget. Perubahan filter tidak memicu pembacaan ulang 11 juta baris.
- **Penyediaan data di HuggingFace Spaces:** file Parquet tidak ikut repo (`.gitignore`), sehingga aplikasi mengunduh file bulanan dari TLC saat pertama kali berjalan (`src/download_data.py`). Dokumentasi HF menyebut disk Spaces **tidak persisten**, jadi unduhan ulang terjadi setiap *cold start* (waktu unduh belum diukur). Alternatif yang dipertimbangkan: menyimpan kubus agregat kecil di repo dengan pengecualian `.gitignore`.
- **Batas sumber daya:** dokumentasi HF menyebut CPU Basic 2 vCPU, 16 GB RAM, 50 GB disk (https://huggingface.co/docs/hub/main/spaces-gpus). Karena hanya agregat yang dimuat, kebutuhan memori diperkirakan jauh di bawah itu [belum diukur].
- Tidak ada dataset besar di `st.session_state`.

---

## 5. Rencana Tampilan Dashboard (Wireframe & Fitur UI)

1. **Header & Key Metrics KPI:**
   - 4 kartu: **Total perjalanan** (terfilter), **Rata-rata tarif** (`fare_amount`), **Hari tersibuk** (rekor volume), **Perubahan jumlah perjalanan** Maret terhadap Januari (%).
2. **Filter Interaktif (Sidebar):**
   - Pilihan borough/zona, slider rentang tanggal, filter jenis pembayaran, dan pemilih metrik (tarif / durasi / jarak).
3. **Panel Visualisasi Utama:**
   - **Tab 1 — Tren Temporal:** line chart perjalanan dan tarif harian dengan range slider dan moving average 7 hari.
   - **Tab 2 — Analisis Distribusi & Anomali:** box plot tarif per jenis pembayaran dan deteksi hari pencilan (IQR).
   - **Tab 3 — Peta Wilayah / Spasial:** choropleth zona taksi (jumlah perjalanan atau rata-rata tarif per zona jemput).
   - **Tab 4 — Tabel Data Detail:** tabel agregat terfilter dengan opsi unduh CSV ringkasan (bukan 11 juta baris mentah).

---

## 6. Pembagian Tugas & Tanggung Jawab Anggota Tim

| Anggota Tim | Tanggung Jawab Utama di Phase 1 - 4 |
|-------------|-------------------------------------|
| Mahasiswa 1 [isi nama] | Desain arsitektur, data pipeline (`src/download_data.py`, view `transaksi`), dan integrasi Dockerfile |
| Mahasiswa 2 [isi nama] | Penyusunan kueri analitik DuckDB (`src/queries.py`), optimasi agregat/kubus, dan EDA |
| Mahasiswa 3 [isi nama] | Desain antarmuka Streamlit, visualisasi Plotly (termasuk peta zona), dan deployment ke HF Spaces |

---

## 7. Risiko & Hal yang Belum Terverifikasi

1. **Angka baris dan ukuran berasal dari sumber pihak ketiga.** Bukti yang sah adalah keluaran `python -m src.download_data --verify` dari file yang benar-benar diunduh tim.
2. **Skema dapat berubah.** TLC menyatakan skema Parquet mungkin distandarkan di masa depan; kolom `cbd_congestion_fee` hanya ada pada data 2025 ke atas. Cek dengan `DESCRIBE` sebelum Phase 2.
3. **Nama kolom tabel zona** (`LocationID`, `Borough`, `Zone`, `service_zone`) berasal dari dokumentasi pihak ketiga; cek langsung pada `taxi_zone_lookup.csv`. ID zona tertentu bisa berarti "tidak diketahui"; cek isinya sebelum dipakai di peta.
4. **Peta choropleth butuh data geometri.** Shapefile resmi (`taxi_zones.zip`) mungkin perlu dikonversi ke GeoJSON berkoordinat lintang-bujur agar dapat dipakai Plotly; alternatif GeoJSON dari NYC Open Data (https://catalog.data.gov/dataset/nyc-taxi-zones). Belum diuji, dan ukuran file belum diketahui.
5. **Zona waktu cap waktu tidak dinyatakan** pada kamus data yang dibaca; diasumsikan waktu lokal NYC. Verifikasi sebelum menafsirkan pola per jam.
6. **Ambang pembersihan** adalah asumsi awal; jumlah baris yang dibuang belum diukur.
7. **Deployment HF Spaces.** Aksesibilitas akun gratis untuk Space berbasis Docker perlu dicek sekarang: satu halaman dokumentasi HF menyebut Space Docker/Gradio memerlukan paket berbayar, sumber lain menyebut gratis. Space gratis juga tidur setelah ±48 jam tanpa aktivitas dan disk tidak persisten.
8. **Unduhan dari CloudFront belum diuji dari lingkungan penyusun**; `src/download_data.py` sudah diuji (melanjutkan unduhan, batas ukuran, verifikasi) terhadap server lokal tiruan.
9. **Bukan konteks Indonesia.** Gambar syarat dataset terbaru tidak menyebut bahasa atau wilayah, tetapi konfirmasikan ke dosen.
