---
icon: lucide/crosshair
---

# Extracting Point Time Series from ERA5

Learn how to extract wave and wind parameters at a specific location using Python, xarray, and Dask, without unnecessarily loading an entire gridded dataset into memory.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/monsun-labs/extract-point/blob/main/notebooks/extract_point.ipynb)
&nbsp;
[View on GitHub :fontawesome-brands-github:](https://github.com/monsun-labs/extract-point){ .md-button }

---

## The problem

Imagine you need hourly significant wave height (Hs), peak wave period (Tp), and wind speed at an offshore location in the Natuna Sea, around 4°N, 108°E.

Your source data is ERA5, which provides these variables as gridded datasets covering a much larger area. Instead of a simple table containing observations at your location, you're working with multidimensional arrays containing latitude, longitude, and time dimensions.

For a decade of hourly data, even a relatively small extraction task can involve several gigabytes of data. That longer archive is the motivating scenario — the notebook itself runs on a **2024** sample file (~118 MB) so you can follow every step without a multi-GB download.

But you only need the time series at one location.

This is where the way you access the dataset becomes important. Loading an entire variable into memory before selecting a location can be unnecessarily expensive, particularly when working with multiple years of data.

Selecting one grid cell is a tiny fraction of the spatial field (on the order of 0.0001% of cells for a single variable on a global grid). That illustrates the *selection* problem — it does **not** mean only 0.0001% of the physical file bytes are necessarily read. NetCDF chunking and compression affect actual disk I/O.

In this tutorial, we'll explore several approaches to point extraction using xarray, starting with a straightforward method and gradually introducing lazy loading, Dask, and spatial interpolation.

---

## What you'll learn

| Topic | What you'll be able to do |
|---|---|
| NetCDF data model | Understand how gridded metocean data is structured and accessed |
| Lazy loading | Work with datasets without immediately loading all their contents into memory |
| `sel`, `isel`, and `interp` | Choose the appropriate method for extracting values at a geographic location |
| Dask chunking | Process larger datasets using chunked and parallel computation |
| Post-processing | Derive wind parameters and prepare extracted time series for analysis |
| Performance benchmarking | Compare execution time and memory usage across different extraction approaches |

---

## Prerequisites

None — this is the first published Monsun Labs tutorial.
Basic Python familiarity is helpful but not required.

---

## Run the tutorial

Click the Colab badge above, then **Runtime → Run all**.

The notebook bootstraps itself: clones the repo, installs dependencies from
`requirements-notebook.txt`, and downloads the sample ERA5 file (~118 MB) from
[GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data).
No terminal. No CDS account. No local setup.

**Local alternative:**

```bash
git clone https://github.com/monsun-labs/extract-point.git
cd extract-point
mkdir -p data
wget -q -O data/era5_sample.nc \
  https://github.com/monsun-labs/extract-point/releases/download/v0.1-data/era5_sample.nc
pip install -r requirements-notebook.txt
jupyter notebook notebooks/extract_point.ipynb
```

Run the **Step 0** bootstrap cell if the sample file is missing.

Auto-converted notebook Markdown (committed outputs, no re-execution): [body.md](body.md). Figures live under [media/](media/).

---

## Tutorial walkthrough

The notebook is self-contained, but here is what each section covers so you
know what to expect before you open it.

### Step 0 — Environment setup

A single bootstrap cell handles everything on Colab:

- Clones the repo (if needed)
- Installs tutorial dependencies from `requirements-notebook.txt`
- Downloads `era5_sample.nc` from GitHub Releases if missing
- Adds `src/` to the Python path so `extract_utils` is importable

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

### Section 1 — How gridded data actually works

#### 1.1 The data model

ERA5 is not a table. It is a labeled N-dimensional array stored on disk:

```
        time  (8,784 hourly steps for 2024 in the tutorial sample)
       /
      /
     /__________ latitude  (721 points on the global ERA5 grid)
     |
     |__________ longitude (1440 points on the global ERA5 grid)
```

!!! note "Global vs sample file"
    The **tutorial sample** is a **39 × 39** regional slice at **0.25°** around Natuna Sea (~118 MB).
    Native ERA5 wave fields are often stored at **0.5°** globally; wind fields commonly use **0.25°**.
    In this file, all variables share the 39×39 / 0.25° coordinate grid — treat file coordinates as authoritative for indexing.
    The diagram above describes the conceptual global layout — not the sample file dimensions.

Each variable — `swh`, `tp`, `u10`, `v10` — is one such cube.
You want a single vertical "spike" through the time axis at your coordinates.
Loading the entire cube to get that spike is the mistake most scripts make.

#### 1.2 Lazy vs eager loading

One of the most useful concepts to understand when working with xarray is the difference between lazy and eager loading.

When you open a dataset using `xarray.open_dataset()`, xarray generally reads the dataset metadata first rather than immediately loading all variable values into memory. The actual data is accessed when an operation requires it, such as calling `.compute()` or `.values`.

This allows you to select the location and variables you need before triggering the computation.

| Method | Loads to RAM on open? | When it reads data |
|---|---|---|
| `pandas.read_csv` | ✅ Eager — yes | Immediately |
| `xarray.open_dataset` | 🔵 Lazy | Only when `.compute()` / `.values` is called |
| `xarray` + Dask | 🔵 Lazy + chunked | In parallel blocks, on demand |
| `netCDF4` raw | ✅ Eager | Immediately |

A simple way to think about it is:

- Opening a dataset is like checking a library catalogue.
- Selecting a location is like identifying the book and page you need.
- Calling `.compute()` is like retrieving the actual content.

The advantage is that you can define your extraction workflow first and load the required data only when necessary.

!!! tip "File size alone is not the rule"
    A common heuristic is to prefer lazy access once files get into the hundreds of megabytes.
    Treat that as a starting point, not a hard threshold: chunk layout, compression, how many
    variables you touch, and whether you can subset before `.compute()` all matter more than
    a single “~500 MB” cutoff.

#### 1.3 `sel` vs `isel` vs `interp`

Three ways to pick a point — each with a different use case:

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

The tutorial uses `era5_sample.nc`, a pre-sliced ERA5 file:

| Property | Value |
|---|---|
| Location | Natuna Sea, 4°N 108°E (exact grid point present) |
| Grid | **39 × 39** points; median step **0.25°** |
| Period | 2024-01-01 → 2024-12-31, hourly (8784 steps) |
| Variables | `swh` (Hs), `tp`, `u10`, `v10`, `mwd`, `shts`, `mdts`, `mpts` |
| Size | 118,466,500 bytes (~118 MB) |

The file is hosted on [GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data)
and downloaded automatically by the Step 0 bootstrap cell.
No Copernicus CDS account is needed to run the tutorial.

![ERA5 sample download domain around Natuna Sea](media/download_area.png)

---

### Section 3 — Four extraction methods

All four methods extract the same point: **4°N, 108°E**.
The difference is how you stage the read — and how that shows up in **memory use** versus **bytes actually read from disk**.

Peak RAM is what your process holds after the operation. Disk I/O is what the NetCDF library pulls from the file. With chunked or compressed storage, reading one `(lat, lon)` column can still touch whole chunks, so RAM savings from lazy selection do not always equal a proportional reduction in bytes read. The methods below measure runtime and memory; treat “how much of the file was touched” as a separate, format-dependent question.

#### Method 1 — Naive (the wrong pattern)

Shown intentionally so you can see what *not* to do:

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

On the ~118 MB sample this seems tolerable.
On a multi-year, multi-variable ERA5 download (> 5 GB), this crashes most laptops.

#### Method 2 — xarray lazy + `.sel()` ✅ recommended default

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

**~35 KB of array data in memory instead of ~53 MB for the full variable.** Same result at the point — with the I/O caveat above for chunked files.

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

#### When to use Dask

Dask extends this workflow by allowing xarray to process data in smaller chunks.

For a relatively small NetCDF file, using Dask may introduce additional overhead without providing a noticeable performance improvement. However, when working with larger datasets, multiple variables, or longer time periods, chunked processing can help manage memory consumption and make better use of available CPU resources.

The most suitable chunk size depends on the dataset structure, storage format, and operations being performed. It's worth experimenting with different configurations and benchmarking them against your actual workload.

!!! tip "Practical starting points"
    - Teaching sample (~100 MB): lazy `.sel()` without Dask is usually enough
    - Multi-GB or multi-year extracts: try Dask with time (or space) chunks sized to your hardware
    - Always compare against a simple lazy baseline on *your* file — don't assume Dask is faster

#### Method 4 — Bilinear interpolation (when precision matters)

Native ERA5 wave fields are often **0.5°** (~55 km) on the global grid (this sample stores them on the shared 0.25° coordinates).
If your platform sits between grid cells, interpolation gives a better estimate:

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

### Section 4 — Post-processing and export

The utility module `src/extract_utils.py` wraps the full extraction pipeline
into three importable functions:

```python
from extract_utils import extract_point, add_wind_speed, quick_stats

df = extract_point(DATA_PATH, TARGET_LAT, TARGET_LON)
df = add_wind_speed(df)   # adds wind_speed_ms and wind_dir_deg
```

`extract_point` handles variable renaming, dimension detection, and
the `.compute()` call. The result is a standard `pandas.DataFrame`
indexed by UTC datetime — the same shape you'd feed into a metocean screening
workflow: monthly climate tables, exceedance curves, weather-window estimates,
or a first-pass extreme-value check before any certified design study.

#### Available columns after extraction

| Column | Source variable | Unit |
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

#### Output summary (Natuna Sea, 2024)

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

The DataFrame is exported to `natuna_timeseries.csv`. That CSV is a realistic hand-off
into downstream analysis: join with vessel limits, compute seasonal percentiles, or
prototype persistence statistics — then move to dedicated wave-statistics or EVA tools
when the screening step is done.

#### Quick-look time series plot

The notebook produces a **four-panel** plot (Hs, Tp, swell Hs, wind speed / wave direction)
for the first three months of 2024 as a visual sanity check.

![Quick-look time series from the committed notebook output](media/output_26_0.png)

---

### Section 5 — Benchmark: speed and memory

The benchmark measures **both time and peak RAM** across all four methods — because
lazy loading is often about memory headroom as much as wall-clock speed.

**Conditions to keep in mind:**

- **5.1 — Live demo** runs on the ~118 MB teaching file in your environment. Numbers
differ by machine, disk, and library versions; the notebook prints the timings you get.
- **5.2 — Pre-computed charts** in `data/benchmark/` come from maintainer runs on larger
ERA5 files. Learners view PNG/CSV only — no multi-GB download. Treat those as
*representative* results under the conditions documented with the assets, not as a
guarantee for your hardware.

![Pre-computed large-file benchmark chart](media/era5_large_benchmark.png)

Illustrative results on the teaching sample (order-of-magnitude, not certified timings):

| Method | Time | Peak RAM |
|---|---|---|
| Naive full load | ~0.5 s | ~110 MB |
| xarray lazy + sel | ~0.2 s | under 1 MB |
| xarray + Dask | ~2 s | ~10 MB |
| xarray interp | ~1 s | ~7 MB |

Exact numbers vary by machine; the notebook prints live timings in Section 5.1.

!!! note "Why the naive method isn't much slower on the sample"
    The sample file is only ~118 MB — it fits in RAM easily.
    On a real multi-year ERA5 file of several gigabytes, naive loading can take far longer
    and often exhausts memory entirely. The lazy pattern is what scales.
    See the pre-computed charts in `data/benchmark/` (Section 5.2) for representative
    large-file behaviour — not a substitute for benchmarking your own workload.

---

### Section 6 — Site statistics

Percentile summary (`mean`, P90, P99, max) for Hs, Tp, swell, and wind — using
`quick_stats()` from `extract_utils`. Useful as a first-pass design-data sanity check
before formal extreme-value analysis.

---

## Repo structure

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

The sample NetCDF (`era5_sample.nc`, ~118 MB) is **not** in git — it is hosted on
[GitHub Releases](https://github.com/monsun-labs/extract-point/releases/tag/v0.1-data)
and downloaded by the Step 0 cell.

---

## Key functions in `extract_utils.py`

```python
extract_point(nc_path, lat, lon, variables=None, method="nearest",
              chunks=None, rename=DEFAULT_RENAME,
              lat_dim=None, lon_dim=None)
```

Opens a NetCDF file lazily, auto-detects lat/lon dimension names, selects or
interpolates at `(lat, lon)`, computes only the required data, renames columns
to human-readable names, and returns a `pandas.DataFrame` indexed by UTC datetime.

```python
add_wind_speed(df, u_col="u10_ms", v_col="v10_ms")
```

Adds `wind_speed_ms` (magnitude) and `wind_dir_deg` (meteorological convention,
clockwise from north) to the DataFrame.

```python
quick_stats(df, var)
```

Returns mean, std, p50, p90, p95, p99, max, and count for any column —
the starting point for wave statistics and exceedance analysis.

---

## Open data

This tutorial uses [ERA5](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)
from ECMWF via the Copernicus Climate Data Store.
The pre-sliced sample file requires no account — it is hosted directly on GitHub Releases.
To download your own ERA5 slice, see
[`scripts/download_era5.py`](https://github.com/monsun-labs/extract-point/blob/main/scripts/download_era5.py).
See the [Open Data Stack](../../open-data/index.md) for full access notes.

---

Follow [Monsun Labs on LinkedIn](https://www.linkedin.com/company/monsunic)
for release announcements.

---

## Disclaimer

For **education only**. Output is not certified for engineering design,
regulatory submission, or operational decision-making.
