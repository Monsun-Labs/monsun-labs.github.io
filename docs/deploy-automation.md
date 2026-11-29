---
search:
  exclude: true
---

# Deploy automation — Labs → monsun.io/labs

**Audience:** maintainers (Policy B / `tyorus`)  
**Goal:** every push to `monsun-labs/monsun-labs.github.io` `main` rebuilds and publishes https://monsun.io/labs/ within minutes.

## How it works

```text
push to Labs main
    → MonsunLab workflow (python scripts/build_site.py → site/ + site/id/)
    → update labs.monsun.io redirect (gh-pages)
    → repository_dispatch labs-updated  ──►  host deploy-labs.yml
                                              → rebuild Labs with scripts/build_site.py
                                              → commit labs/ (+ labs/id/) on host main
                                              → GitHub Pages serves monsun.io/labs/ and /labs/id/
```

Bilingual details: [I18N.md](../I18N.md). Host must call `python scripts/build_site.py` (see `ops/host-deploy-labs.yml.patch.md`).

Host repository (canonical): `Monsun-Intelligence/Monsun-Intelligence.github.io`  
(`monsunic/monsunic.github.io` is a rename alias of the same repo.)

## One-time credential setup (pick one)

### Option A — GitHub App (preferred)

Short-lived installation tokens; no long-lived PAT on the Labs repo.

1. Open **GitHub → Settings → Developer settings → GitHub Apps → New GitHub App**  
   (or org: `Monsun-Intelligence` → Settings → GitHub Apps).
2. Register an app, for example `monsun-labs-deploy`:
   - **Homepage URL:** `https://monsun.io/labs/`
   - **Webhook:** inactive (uncheck / leave blank)
   - **Repository permissions:**
     - **Contents:** Read and write *(required for `repository_dispatch`)*
     - **Metadata:** Read-only
   - **Where can this App be installed?** Only on this account / selected repos
3. Create the app → **Generate a private key** → download the `.pem`.
4. Note the **App ID** (numeric).
5. **Install** the app on `Monsun-Intelligence/Monsun-Intelligence.github.io` only.
6. In `monsun-labs/monsun-labs.github.io` → Settings → Secrets and variables → Actions, add:
   - `LABS_DEPLOY_APP_ID` = App ID
   - `LABS_DEPLOY_APP_PRIVATE_KEY` = full PEM contents (including `BEGIN` / `END` lines)

### Option B — Fine-grained PAT (interim)

1. As `tyorus` (or another admin on the host), create a **fine-grained PAT**:
   - Resource owner: `Monsun-Intelligence`
   - Repository access: only `Monsun-Intelligence.github.io`
   - Permissions: **Contents: Read and write**, **Metadata: Read-only**
   - Expiration: 90 days or less; calendar a rotation
2. In Labs repo secrets, set:
   - `MONSUNIC_DEPLOY_TOKEN` = the PAT value

The Labs workflow prefers the GitHub App token when present, otherwise the PAT.  
If **neither** is set, the workflow **fails** (no more silent skip).

## Verify

```bash
# After secrets exist, empty commit on main or merge a tiny PR, then:
gh run list --repo monsun-labs/monsun-labs.github.io --workflow MonsunLab --limit 3
gh run list --repo Monsun-Intelligence/Monsun-Intelligence.github.io --workflow "Deploy Labs to monsun.io/labs" --limit 3

# Manual host rebuild (ops escape hatch):
gh workflow run "Deploy Labs to monsun.io/labs" \
  --repo Monsun-Intelligence/Monsun-Intelligence.github.io \
  --ref dev
```

Live check: https://monsun.io/labs/tutorials/extract-point/

## Related

- Labs workflow: `.github/workflows/docs.yml`
- Host workflow (lives on host `dev`): `.github/workflows/deploy-labs.yml`
- Policy B identity: `docs/github-identity-and-workflow.md`
