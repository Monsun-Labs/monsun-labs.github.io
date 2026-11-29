# Monsun Labs

Open-source knowledge hub for metocean analytics — project-first Python tutorials using ERA5, Copernicus, NOAA, and other open data.

**Live site:** [https://monsun.io/labs/](https://monsun.io/labs/)

## Two-repo pattern

| Repo | Role |
|------|------|
| [monsun-labs.github.io](https://github.com/monsun-labs/monsun-labs.github.io) | Public website — landing pages, open-data reference |
| [extract-point](https://github.com/monsun-labs/extract-point) | First tutorial — notebook, code, sample data |

LinkedIn (discovery) → Website (landing pages) → Tutorial repo (Colab + code).

Tutorial notebooks, sample data, and pinned dependencies live in **each tutorial repo**, not in this website repo.

## Quick Start (website)

```bash
pip install zensical
zensical serve          # English preview at http://127.0.0.1:8000
python scripts/build_site.py   # English → site/, Indonesian → site/id/
```

Languages: English at https://monsun.io/labs/ (default); Bahasa Indonesia at https://monsun.io/labs/id/. See [I18N.md](I18N.md).

## Repository structure

```
docs/                   English sources
docs-id/                Bahasa Indonesia sources
zensical.toml           English build
zensical.id.toml        Indonesian build
scripts/build_site.py   Dual-language orchestrator
translation-inventory.yaml
DATA_SOURCES.md         Open-data policy and access notes
I18N.md                 Translation workflow
```

## Publish checklist

When a new tutorial repo ships:

1. Create `docs/tutorials/<slug>/index.md` (landing page with Colab + GitHub links)
2. Add nav entry in `zensical.toml` under Tutorials
3. Add a row to `docs/tutorials/index.md`
4. Optionally update the previous tutorial's "Next step" link

Do not add nav entries or stub pages before the tutorial repo exists.

## Published tutorials

| Tutorial | Repo |
|----------|------|
| Point Extraction | [extract-point](https://github.com/monsun-labs/extract-point) |

## Contributing

1. Fork and branch from `main`
2. Website changes: Colab-ready links, open data only, accurate to what exists in tutorial repos
3. Open a PR — site repo code under [MIT](LICENSE), documentation under CC-BY 4.0

See [DATA_SOURCES.md](DATA_SOURCES.md) for open-data access notes.

## License

- **Code:** [MIT](LICENSE)
- **Documentation:** [CC-BY 4.0](docs/LICENSE-CONTENT.md)
