# Bilingual implementation — verification evidence

**Date:** 2026-11-29  
**Zensical:** 0.1.4  
**Orchestrator:** `python scripts/build_site.py`

## Local build

| Check | Result |
|-------|--------|
| EN homepage `site/index.html` | Pass (`lang=en`, canonical `https://monsun.io/labs/`) |
| ID homepage `site/id/index.html` | Pass (`lang=id`, canonical `https://monsun.io/labs/id/`) |
| EN tutorial paths unchanged | Pass |
| ID mirrored under `site/id/` | Pass |
| Per-page hreflang en/id/x-default | Pass (sample: extract-point) |
| Language selector labels | Pass |
| `language-switch.js` included | Pass |
| Media under `site/id/tutorials/extract-point/media/` | Pass |
| `site/language-map.json` + `site/id/language-map.json` | Pass |
| Unit tests `tests.test_i18n_build` | 8/8 OK |

## Automated tests

```text
python -m unittest tests.test_i18n_build -v
Ran 8 tests in ~0.6s — OK
```

## Deployment wiring

| Item | Status |
|------|--------|
| Labs `.github/workflows/docs.yml` calls `scripts/build_site.py` + unittest | Done (this repo) |
| Host `deploy-labs.yml` bilingual orchestrator | PR opened: https://github.com/Monsun-Intelligence/Monsun-Intelligence.github.io/pull/2 |
| Live `https://monsun.io/labs/` | 200 (existing English site) |
| Live `https://monsun.io/labs/id/` | **404** as of 2026-11-29 — expected until Labs merge + host PR #2 deploy |

## Known limitations

1. `docs-id/tutorials/extract-point/body.md` is an intentional **stub** (inventory status `stub`); full notebook Markdown remains English.
2. Live bilingual URLs cannot be confirmed until both repos deploy the orchestrator.
3. Host workflow file lives on host `dev`; deploy job still publishes site content to host `main` `labs/`.

## Remaining work (ops)

1. Review/merge Labs bilingual changes (Policy B / `tyorus`).
2. Merge host PR #2 into `dev` and ensure the running workflow picks it up.
3. Confirm live `/labs/` and `/labs/id/` after dispatch.
