---
icon: lucide/crosshair
---

# Mengekstrak Deret Waktu Titik dari ERA5

Pelajari cara mengekstrak parameter gelombang dan angin di lokasi tertentu menggunakan Python, xarray, dan Dask, tanpa memuat seluruh dataset bergrid ke memori tanpa perlu.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/monsun-labs/extract-point/blob/main/notebooks/extract_point.ipynb)
&nbsp;
[Lihat di GitHub :fontawesome-brands-github:](https://github.com/monsun-labs/extract-point){ .md-button }

---

## Permasalahan

Bayangkan Anda membutuhkan tinggi gelombang signifikan (Hs), periode puncak gelombang (Tp), dan kecepatan angin per jam di lokasi lepas pantai di Laut Natuna, sekitar 4°N, 108°E.

Sumber datanya adalah ERA5, yang menyediakan variabel-variabel tersebut sebagai dataset bergrid yang mencakup area jauh lebih luas. Alih-alih tabel sederhana berisi observasi di lokasi Anda, Anda bekerja dengan array multidimensi yang memuat dimensi lintang, bujur, dan waktu.

Untuk satu dekade data per jam, bahkan tugas ekstraksi yang relatif kecil dapat melibatkan beberapa gigabyte data. Arsip yang lebih panjang itulah skenario yang mendorong tutorial ini — notebook sendiri berjalan pada file sampel **2024** (~118 MB) agar Anda dapat mengikuti setiap langkah tanpa unduhan multi-GB.

Namun Anda hanya membutuhkan deret waktu di satu lokasi.

Di sinilah cara Anda mengakses dataset menjadi penting. Memuat seluruh variabel ke memori sebelum memilih lokasi bisa sangat mahal tanpa perlu, terutama saat bekerja dengan data multi-tahun.

Memilih satu sel grid hanyalah sebagian kecil dari medan spasial (urutan 0,0001% sel untuk satu variabel pada grid global). Itu mengilustrasikan masalah *seleksi* — **bukan** berarti hanya 0,0001% byte file fisik yang pasti dibaca. Chunking dan kompresi NetCDF memengaruhi I/O disk aktual.

Dalam tutorial ini, kita akan menjelajahi beberapa pendekatan ekstraksi titik menggunakan xarray, mulai dari metode yang lugas, lalu secara bertahap memperkenalkan lazy loading, Dask, dan interpolasi spasial.

---

## Yang akan Anda pelajari

| Topik | Yang akan Anda bisa lakukan |
|---|---|
| Model data NetCDF | Memahami bagaimana data metocean bergrid distruktur dan diakses |
| Lazy loading | Bekerja dengan dataset tanpa langsung memuat seluruh isinya ke memori |
| `sel`, `isel`, and `interp` | Memilih metode yang tepat untuk mengekstrak nilai di lokasi geografis |
| Chunking Dask | Memproses dataset yang lebih besar dengan komputasi ter-chunk dan paralel |
| Pasca-pemrosesan | Menurunkan parameter angin dan menyiapkan deret waktu hasil ekstraksi untuk analisis |
| Benchmark performa | Membandingkan waktu eksekusi dan penggunaan memori antar pendekatan ekstraksi |

---

## Prasyarat

Tidak ada — ini adalah tutorial Monsun Labs pertama yang dipublikasikan.
Keakraban dasar dengan Python membantu tetapi tidak wajib.

---

## Menjalankan tutorial

Klik badge Colab di atas, lalu **Runtime → Run all**.

Notebook menyiapkan dirinya sendiri: meng-clone repo, menginstal dependensi dari
`requirements-notebook.txt`, dan mengunduh file sampel ERA5 (~118 MB) dari
[GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data).
Tanpa terminal. Tanpa akun CDS. Tanpa penyiapan lokal.

**Alternatif lokal:**

```bash
git clone https://github.com/monsun-labs/extract-point.git
cd extract-point
mkdir -p data
wget -q -O data/era5_sample.nc \
  https://github.com/monsun-labs/extract-point/releases/download/v0.1-data/era5_sample.nc
pip install -r requirements-notebook.txt
jupyter notebook notebooks/extract_point.ipynb
```

Jalankan sel bootstrap **Step 0** jika file sampel belum ada.

Markdown notebook hasil konversi otomatis (output yang sudah di-commit, tanpa eksekusi ulang): [body.md](body.md). Gambar ada di [media/](media/).

---

## Ringkasan tutorial

Notebook mandiri, tetapi berikut ini cakupan tiap bagian agar Anda
tahu apa yang diharapkan sebelum membukanya.

### Step 0 — Penyiapan lingkungan

Satu sel bootstrap menangani semuanya di Colab:

- Meng-clone repo (jika perlu)
- Menginstal dependensi tutorial dari `requirements-notebook.txt`
- Mengunduh `era5_sample.nc` dari GitHub Releases jika belum ada
- Menambahkan `src/` ke Python path agar `extract_utils` dapat diimpor

```python
# On Colab this runs git clone, pip install, and wget automatically.
# Locally it just resolves DATA_PATH and confirms the file is present.
print(f"✅ Environment ready | repo: {REPO_ROOT.name} | data: {DATA_PATH.name}")
```

```
Sample data OK: era5_sample.nc (~118 MB)
✅ Environment ready | repo: extract-point | data: era5_sample.nc
```

---

### Section 1 — Cara kerja data bergrid

#### 1.1 Model data

ERA5 bukan tabel. Ini array berdimensi-N berlabel yang disimpan di disk:

```
        time  (8,784 hourly steps for 2024 in the tutorial sample)
       /
      /
     /__________ latitude  (721 points on the global ERA5 grid)
     |
     |__________ longitude (1440 points on the global ERA5 grid)
```

!!! note "Global vs file sampel"
    **File sampel tutorial** adalah irisan regional **39 × 39** pada **0.25°** di sekitar Laut Natuna (~118 MB).
    Bidang gelombang ERA5 asli sering disimpan pada **0.5°** secara global; bidang angin umumnya memakai **0.25°**.
    Dalam file ini, semua variabel berbagi grid koordinat 39×39 / 0.25° — anggap koordinat file sebagai acuan untuk pengindeksan.
    Diagram di atas menggambarkan tata letak global konseptual — bukan dimensi file sampel.

Setiap variabel — `swh`, `tp`, `u10`, `v10` — adalah satu kubus seperti itu.
Anda menginginkan satu "tusuk" vertikal melalui sumbu waktu di koordinat Anda.
Memuat seluruh kubus hanya untuk mendapatkan tusuk itu adalah kesalahan yang paling sering dilakukan skrip.

#### 1.2 Lazy vs eager loading

Salah satu konsep paling berguna saat bekerja dengan xarray adalah perbedaan antara lazy dan eager loading.

Saat Anda membuka dataset dengan `xarray.open_dataset()`, xarray umumnya membaca metadata dataset terlebih dahulu alih-alih langsung memuat semua nilai variabel ke memori. Data aktual diakses ketika operasi membutuhkannya, misalnya saat memanggil `.compute()` atau `.values`.

Ini memungkinkan Anda memilih lokasi dan variabel yang dibutuhkan sebelum memicu komputasi.

| Metode | Dimuat ke RAM saat buka? | Kapan data dibaca |
|---|---|---|
| `pandas.read_csv` | ✅ Eager — ya | Segera |
| `xarray.open_dataset` | 🔵 Lazy | Hanya saat `.compute()` / `.values` dipanggil |
| `xarray` + Dask | 🔵 Lazy + chunked | Dalam blok paralel, sesuai permintaan |
| `netCDF4` raw | ✅ Eager | Segera |

Cara sederhana memikirkannya:

- Membuka dataset seperti memeriksa katalog perpustakaan.
- Memilih lokasi seperti menentukan buku dan halaman yang Anda butuhkan.
- Memanggil `.compute()` seperti mengambil isi sebenarnya.

Keuntungannya, Anda dapat mendefinisikan alur kerja ekstraksi terlebih dahulu dan memuat data yang diperlukan hanya saat dibutuhkan.

!!! tip "Ukuran file saja bukan aturan mutlak"
    Heuristik umum adalah lebih memilih akses lazy setelah file mencapai ratusan megabyte.
    Anggap itu titik awal, bukan ambang keras: tata chunk, kompresi, berapa banyak
    variabel yang Anda sentuh, dan apakah Anda bisa mensubset sebelum `.compute()` semua
    lebih penting daripada satu batas “~500 MB”.

#### 1.3 `sel` vs `isel` vs `interp`

Tiga cara memilih satu titik — masing-masing dengan kasus penggunaan berbeda:

```python
# Setup: detect the grid indices properly — never hardcode them
import numpy as np, xarray as xr
ds = xr.open_dataset(DATA_PATH)          # lazy — instant
lat_idx = int(np.abs(ds.latitude.values  - TARGET_LAT).argmin())
lon_idx = int(np.abs(ds.longitude.values - TARGET_LON).argmin())
```

```
Nearest grid point:  lat[19] = 4.00°N
                     lon[19] = 108.00°E
```

```python
# METHOD 1 — sel: label-based, snaps to nearest grid cell
ts_sel = ds["swh"].sel(latitude=TARGET_LAT, longitude=TARGET_LON,
                       method="nearest")

# METHOD 2 — isel: index-based (use the derived indices above, not magic numbers)
ts_isel = ds["swh"].isel(latitude=lat_idx, longitude=lon_idx)

# METHOD 3 — interp: bilinear, for points that sit between grid cells
ts_interp = ds["swh"].interp(latitude=TARGET_LAT, longitude=TARGET_LON)

# None of these have materialised the array yet — all still lazy
```

---

### Section 2 — Data

Tutorial memakai `era5_sample.nc`, file ERA5 yang sudah di-iris:

| Properti | Nilai |
|---|---|
| Lokasi | Laut Natuna, 4°N 108°E (titik grid persis tersedia) |
| Grid | **39 × 39** titik; langkah median **0.25°** |
| Periode | 2024-01-01 → 2024-12-31, per jam (8784 langkah) |
| Variabel | `swh` (Hs), `tp`, `u10`, `v10`, `mwd`, `shts`, `mdts`, `mpts` |
| Ukuran | 118,466,500 bytes (~118 MB) |

File di-host di [GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data)
dan diunduh otomatis oleh sel bootstrap Step 0.
Tidak perlu akun Copernicus CDS untuk menjalankan tutorial.

![Domain unduhan sampel ERA5 di sekitar Laut Natuna](media/download_area.png)

---

### Section 3 — Empat metode ekstraksi

Keempat metode mengekstrak titik yang sama: **4°N, 108°E**.
Perbedaannya pada cara Anda mengatur pembacaan — dan bagaimana itu tercermin dalam **penggunaan memori** versus **byte yang benar-benar dibaca dari disk**.

RAM puncak adalah yang dipegang proses Anda setelah operasi. I/O disk adalah yang ditarik pustaka NetCDF dari file. Dengan penyimpanan ter-chunk atau terkompresi, membaca satu kolom `(lat, lon)` masih dapat menyentuh seluruh chunk, jadi penghematan RAM dari seleksi lazy tidak selalu setara dengan pengurangan proporsional byte yang dibaca. Metode di bawah mengukur runtime dan memori; anggap “berapa banyak file yang disentuh” sebagai pertanyaan terpisah yang bergantung format.

#### Method 1 — Naif (pola yang salah)

Ditampilkan sengaja agar Anda melihat apa yang *tidak* boleh dilakukan:

```python
ds_eager = xr.open_dataset(DATA_PATH, chunks=None)  # forces eager
hs_wrong = ds_eager["swh"].values                   # loads EVERYTHING into RAM
point    = hs_wrong[:, lat_idx, lon_idx]            # then slices
```

```
Loaded full array: 53.4 MB
Time: 0.15s
❌ Don't do this on a 2 GB file — you'd load 2 GB for one point
```

Pada sampel ~118 MB ini terlihat masih dapat ditoleransi.
Pada unduhan ERA5 multi-tahun, multi-variabel (> 5 GB), ini membuat sebagian besar laptop crash.

#### Method 2 — xarray lazy + `.sel()` ✅ rekomendasi default

```python
ds       = xr.open_dataset(DATA_PATH)          # lazy — reads only the header
hs_point = ds["swh"].sel(
    latitude=TARGET_LAT, longitude=TARGET_LON,
    method="nearest",
).compute()                                    # materialises only the selected slice
```

```
Extracted 8784 timesteps
Memory used: 35.1 KB
Time: 0.06s ✅
```

**~35 KB data array di memori, bukan ~53 MB untuk seluruh variabel.** Hasil sama di titik — dengan catatan I/O di atas untuk file ter-chunk.

#### Method 3 — xarray + Dask

```python
ds_dask = xr.open_dataset(DATA_PATH, chunks={"time": 500})  # chunked
hs_dask = ds_dask["swh"].sel(
    latitude=TARGET_LAT, longitude=TARGET_LON, method="nearest"
).compute()
```

```
Dask extraction: 8784 timesteps in 0.16s
```

#### Kapan memakai Dask

Dask memperluas alur kerja ini dengan memungkinkan xarray memproses data dalam potongan lebih kecil.

Untuk file NetCDF yang relatif kecil, memakai Dask bisa menambah overhead tanpa peningkatan performa yang terasa. Namun saat bekerja dengan dataset lebih besar, banyak variabel, atau periode waktu lebih panjang, pemrosesan ter-chunk dapat membantu mengelola konsumsi memori dan memanfaatkan sumber daya CPU.

Ukuran chunk yang paling cocok bergantung struktur dataset, format penyimpanan, dan operasi yang dilakukan. Layak bereksperimen dengan konfigurasi berbeda dan membandingkannya pada beban kerja aktual Anda.

!!! tip "Titik awal praktis"
    - Sampel pengajaran (~100 MB): lazy `.sel()` tanpa Dask biasanya sudah cukup
    - Ekstrak multi-GB atau multi-tahun: coba Dask dengan chunk waktu (atau ruang) sesuai perangkat Anda
    - Selalu bandingkan dengan baseline lazy sederhana pada *file Anda* — jangan mengasumsikan Dask selalu lebih cepat

#### Method 4 — Interpolasi bilinear (saat presisi penting)

Bidang gelombang ERA5 asli sering **0.5°** (~55 km) pada grid global (sampel ini menyimpannya pada koordinat 0.25° bersama).
Jika platform Anda berada di antara sel grid, interpolasi memberi estimasi lebih baik:

```python
# Platform at 4.12°N, 108.37°E — between ERA5 grid points
hs_interp = ds["swh"].interp(
    latitude=TARGET_LAT + 0.12,
    longitude=TARGET_LON + 0.37,
    method="linear",
).compute()
```

```
Mean difference (nearest vs interp): 0.0082 m
→ For offshore engineering, use interp for site-specific reports
```

---

### Section 4 — Pasca-pemrosesan dan ekspor

Modul utilitas `src/extract_utils.py` membungkus seluruh pipeline ekstraksi
menjadi tiga fungsi yang dapat diimpor:

```python
from extract_utils import extract_point, add_wind_speed, quick_stats

df = extract_point(DATA_PATH, TARGET_LAT, TARGET_LON)
df = add_wind_speed(df)   # adds wind_speed_ms and wind_dir_deg
```

`extract_point` menangani penggantian nama variabel, deteksi dimensi, dan
pemanggilan `.compute()`. Hasilnya adalah `pandas.DataFrame` standar
berindeks datetime UTC — bentuk yang sama untuk alur skrining metocean:
tabel iklim bulanan, kurva depasan, estimasi weather window,
atau pemeriksaan nilai ekstrem tahap awal sebelum studi desain bersertifikat.

#### Kolom yang tersedia setelah ekstraksi

| Kolom | Variabel sumber | Satuan |
|---|---|---|
| `hs_m` | `swh` | m |
| `tp_s` | `tp` | s |
| `wave_dir_deg` | `mwd` | ° |
| `swell_hs_m` | `shts` | m |
| `swell_dir_deg` | `mdts` | ° |
| `swell_tp_s` | `mpts` | s |
| `u10_ms` | `u10` | m/s |
| `v10_ms` | `v10` | m/s |
| `wind_speed_ms` | computed | m/s |
| `wind_dir_deg` | computed | ° (met convention) |

#### Ringkasan keluaran (Laut Natuna, 2024)

```
         u10_ms    v10_ms      hs_m      tp_s  wind_speed_ms  wind_dir_deg
count  8784.000  8784.000  8784.000  8784.000       8784.000      8784.000
mean     -0.273    -0.243     0.588     5.221          4.249        144.682
std       3.021     3.691     0.304     2.104          2.197         99.198
min      -7.640   -10.104     0.127     1.998          0.063          0.088
50%      -0.446    -0.377     0.522     4.586          4.094        156.546
95%       4.621     5.972     1.113     8.740          8.091        330.124
max      11.642     9.937     2.612    11.098         12.972        359.997

Missing values: 0 across all columns ✅
```

DataFrame diekspor ke `natuna_timeseries.csv`. CSV itu serah terima realistis
ke analisis hilir: gabung dengan batas kapal, hitung persentil musiman, atau
prototipe statistik persistensi — lalu pindah ke alat statistik gelombang atau EVA khusus
setelah langkah skrining selesai.

#### Plot deret waktu quick-look

Notebook menghasilkan plot **empat panel** (Hs, Tp, swell Hs, kecepatan angin / arah gelombang)
untuk tiga bulan pertama 2024 sebagai pemeriksaan visual cepat.

![Deret waktu quick-look dari output notebook yang di-commit](media/output_26_0.png)

---

### Section 5 — Benchmark: kecepatan dan memori

Benchmark mengukur **waktu dan RAM puncak** untuk keempat metode — karena
lazy loading sering tentang ruang memori sama pentingnya dengan kecepatan wall-clock.

**Kondisi yang perlu diingat:**

- **5.1 — Demo langsung** berjalan pada file pengajaran ~118 MB di lingkungan Anda. Angka
berbeda menurut mesin, disk, dan versi pustaka; notebook mencetak waktu yang Anda dapatkan.
- **5.2 — Grafik yang sudah dihitung** di `data/benchmark/` berasal dari run maintainer pada file
ERA5 yang lebih besar. Peserta hanya melihat PNG/CSV — tanpa unduhan multi-GB. Anggap itu hasil
*representatif* dalam kondisi yang didokumentasikan bersama aset, bukan jaminan untuk perangkat Anda.

![Grafik benchmark file besar yang sudah dihitung](media/era5_large_benchmark.png)

Hasil ilustratif pada sampel pengajaran (orde magnitudo, bukan waktu bersertifikat):

| Metode | Waktu | RAM puncak |
|---|---|---|
| Naive full load | ~0.5 s | ~110 MB |
| xarray lazy + sel | ~0.2 s | under 1 MB |
| xarray + Dask | ~2 s | ~10 MB |
| xarray interp | ~1 s | ~7 MB |

Angka pasti bervariasi menurut mesin; notebook mencetak waktu langsung di Section 5.1.

!!! note "Mengapa metode naif tidak jauh lebih lambat pada sampel"
    File sampel hanya ~118 MB — mudah muat di RAM.
    Pada file ERA5 multi-tahun nyata berukuran beberapa gigabyte, pemuatan naif bisa jauh lebih lama
    dan sering menghabiskan memori sepenuhnya. Pola lazy yang dapat diskalakan.
    Lihat grafik yang sudah dihitung di `data/benchmark/` (Section 5.2) untuk perilaku
    file besar yang representatif — bukan pengganti benchmark pada beban kerja Anda sendiri.

---

### Section 6 — Statistik lokasi

Ringkasan persentil (`mean`, P90, P99, max) untuk Hs, Tp, swell, dan angin — memakai
`quick_stats()` dari `extract_utils`. Berguna sebagai pemeriksaan sanity data desain tahap awal
sebelum analisis nilai ekstrem formal.

---

## Struktur repo

```
extract-point/
├── notebooks/
│   └── extract_point.ipynb        ← main tutorial (Colab-ready)
├── src/
│   └── extract_utils.py           ← extract_point(), add_wind_speed(), quick_stats()
├── scripts/
│   ├── download_era5.py           ← CDS downloader (maintainers)
│   └── plot_download_area.py      ← domain visualizer
├── benchmarks/
│   ├── benchmark.py               ← standalone benchmark CLI
│   └── generate_assets.py         ← build data/benchmark/ charts (maintainers)
├── data/
│   ├── benchmark/                 ← pre-computed PNG + CSV for Section 5.2
│   └── README.md                  ← sample file spec and regen instructions
├── requirements-notebook.txt      ← tutorial deps (Colab + local notebook)
└── requirements.txt               ← full deps including cartopy / cdsapi
```

File NetCDF sampel (`era5_sample.nc`, ~118 MB) **tidak** ada di git — di-host di
[GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data)
dan diunduh oleh sel Step 0.

---

## Fungsi utama di `extract_utils.py`

```python
extract_point(nc_path, lat, lon, variables=None, method="nearest",
              chunks=None, rename=DEFAULT_RENAME,
              lat_dim=None, lon_dim=None)
```

Membuka file NetCDF secara lazy, mendeteksi otomatis nama dimensi lat/lon, memilih atau
menginterpolasi di `(lat, lon)`, menghitung hanya data yang diperlukan, mengganti nama kolom
menjadi nama yang mudah dibaca, dan mengembalikan `pandas.DataFrame` berindeks datetime UTC.

```python
add_wind_speed(df, u_col="u10_ms", v_col="v10_ms")
```

Menambahkan `wind_speed_ms` (magnitudo) dan `wind_dir_deg` (konvensi meteorologi,
searah jarum jam dari utara) ke DataFrame.

```python
quick_stats(df, var)
```

Mengembalikan mean, std, p50, p90, p95, p99, max, dan count untuk kolom apa pun —
titik awal statistik gelombang dan analisis depasan.

---

## Open data

Tutorial ini memakai [ERA5](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)
dari ECMWF melalui Copernicus Climate Data Store.
File sampel yang sudah di-iris tidak memerlukan akun — di-host langsung di GitHub Releases.
Untuk mengunduh irisan ERA5 Anda sendiri, lihat
[`scripts/download_era5.py`](https://github.com/monsun-labs/extract-point/blob/main/scripts/download_era5.py).
Lihat [Tumpukan Data Terbuka](../../open-data/index.md) untuk catatan akses lengkap.

---

Ikuti [Monsun Labs di LinkedIn](https://www.linkedin.com/company/monsunic)
untuk pengumuman rilis.

---

## Penafian

**Hanya untuk pendidikan.** Keluaran tidak bersertifikat untuk desain rekayasa,
pengajuan regulasi, atau pengambilan keputusan operasional.