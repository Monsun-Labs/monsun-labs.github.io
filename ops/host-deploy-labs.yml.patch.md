# Host workflow change — bilingual Labs build

**Repo:** `Monsun-Intelligence/Monsun-Intelligence.github.io`  
**File:** `.github/workflows/deploy-labs.yml`  
**Why:** Host currently runs a single `zensical build --clean`. Indonesian pages under `site/id/` are only produced by `scripts/build_site.py`.

## Required change

Replace the build step:

```yaml
      - name: Build Labs documentation
        run: |
          pip install zensical
          cd monsun-labs
          zensical build --clean
```

with:

```yaml
      - name: Build Labs documentation (EN + ID)
        run: |
          pip install zensical
          cd monsun-labs
          python scripts/build_site.py
```

The existing publish step (`cp -r monsun-labs/site/* labs/`) already copies `id/` when present — no publish-path change required.

## Apply

Host PR (ready for review): https://github.com/Monsun-Intelligence/Monsun-Intelligence.github.io/pull/2  

Canonical workflow copy in this repo: [`ops/deploy-labs.yml`](deploy-labs.yml).

After Labs bilingual changes are on `main`, merge the host PR into `dev` (host workflow source branch) so the next `labs-updated` dispatch builds both languages.
