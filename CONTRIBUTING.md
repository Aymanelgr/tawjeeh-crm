# Continuing work on Tawjeeh CRM

Use this Git checkout for future development. Your original OneDrive folder is a separate
snapshot and is preserved; changes there do not automatically appear in this checkout.

## Make an update

From the project folder:

```bash
git status
git pull --ff-only
git switch -c feat/your-change
```

Commit or stash unfinished changes before pulling or switching branches.
After editing, run the appropriate checks, review what you will publish, and push:

```bash
git status
git add path/to/changed-file
git diff --cached
git commit -m "Describe the change"
git push -u origin HEAD
```

Open a pull request into `main` when ready. For a small update already made on `main`,
review and commit your changed files, then use `git push`.

## Validation

On the supported Ubuntu/WSL host with Docker configured:

```bash
make validate
make test
```

Frontend checks can also run directly with Node.js 22:

```bash
cd frontend
npm ci
npm run lint
npm test
npm run build
```

For a configured Python 3.12 environment, backend checks can run directly:

```bash
cd backend
python -m pip install -r requirements-dev.txt
ruff check app tests
python -m pytest -q --cov=app --cov-branch --cov-report=term-missing
```

GitHub Actions performs source validation, backend lint/coverage, and frontend lint,
tests, and build. Live Keycloak/CRM workflows remain separate checks against a configured
test deployment; CI does not publish or replace a running installation.

## Keep runtime data private

- Keep `.env`, generated passwords, tokens, uploads, CRM exports, backups, and logs local.
- Use `.env.example` to document configuration without real credentials.
- Keep lockfiles, source documentation, migrations, tests, and required assets in Git.
- Add an Alembic migration when changing the database schema.
- Use synthetic identities and records for shared examples.
- Check the Git diff before pushing and update the guides when behavior changes.

The installer and deployment commands are documented in [README.md](README.md).
Use `make update` on a configured deployment only when you intend to update that service.
