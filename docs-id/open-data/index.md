---
icon: lucide/database
---

# Tumpukan Data Terbuka

Monsun Labs hanya memakai **data terbuka** — tutorial yang dapat direproduksi dengan ERA5, Copernicus Marine, NOAA, GLOSS, dan IOWAGA.

## Sumber Utama

| Sumber | Akses | Digunakan untuk |
|--------|--------|-----------------|
| [ERA5](https://cds.climate.copernicus.eu/) | `cdsapi` | Angin, gelombang, SST, tekanan |
| [Copernicus Marine](https://marine.copernicus.eu/) | `copernicusmarine` | Arus, SSH, SST, gelombang |
| [Open-Meteo Marine](https://open-meteo.com/en/docs/marine-weather-api) | REST API | SST, tinggi gelombang |
| [NOAA CO-OPS](https://tidesandcurrents.noaa.gov/) | Unduh / API | Pasang surut, muka laut |
| [GLOSS](https://www.gloss-sealevel.org/) | Katalog stasiun | Muka laut |
| [IOWAGA WW3](https://polar.ncep.noaa.gov/waves/hindcasts/nopp-phase1.php) | ERDDAP | Hs, Tp, arah |
| Altimetri satelit | Copernicus / AVISO | Validasi SSH |

## Pustaka Inti

| Pustaka | Peran |
|---------|------|
| `xarray` + `netCDF4` | I/O NetCDF, lazy loading |
| `pandas` | Ekspor CSV, pengindeksan waktu |
| `cartopy` + `matplotlib` | Peta dan gambar |
| `utide` / `pytides` | Analisis pasang surut |
| `erddapy` | Akses ERDDAP / WW3 |

## Data Sampel

File sampel tutorial **tidak** di-commit ke git. File tersebut dikirim sebagai aset GitHub Release dan diunduh oleh bootstrap setiap notebook — misalnya [extract-point `v0.1-data`](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data) (~118 MB ERA5 NetCDF). Spesifikasi dan checksum ada di `data/README.md` masing-masing repositori tutorial.

Petunjuk akses lengkap dan persyaratan atribusi ada di [DATA_SOURCES.md](https://github.com/monsun-labs/monsun-labs.github.io/blob/main/DATA_SOURCES.md) di GitHub.

## Dependensi

Setiap repositori tutorial menetapkan `requirements.txt` atau `environment.yml` sendiri. Periksa repositori tutorial sebelum menjalankan secara lokal atau di Colab.

## Baru dengan Tumpukan Ini?

Mulai dari [tutorial Ekstraksi Titik](../tutorials/extract-point/) — memakai sampel ERA5 yang di-host di GitHub Releases. Tidak perlu kunci API untuk menjalankan notebook.
