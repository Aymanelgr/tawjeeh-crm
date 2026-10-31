# Tawjeeh CRM

![CI](https://github.com/Aymanelgr/tawjeeh-crm/actions/workflows/ci.yml/badge.svg)

**Development repository:** this snapshot is prepared for continued work. GitHub stores
the source; the application runs on your own Ubuntu/WSL or server environment.

```bash
git clone https://github.com/Aymanelgr/tawjeeh-crm.git
cd tawjeeh-crm
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for future updates and validation. Secrets, live
CRM data, backups, logs, dependencies, and generated presentation output are excluded.

Tawjeeh CRM is a self-hosted lead acquisition and guidance-sales workspace. It is built for education or advisory organizations that need to publish campaign forms, qualify applicants, assign advisors, recommend services, and track conversions without relying on spreadsheets.

New administrators should start with [USER_GUIDE.md](USER_GUIDE.md). It explains CRM terminology, every role, first-time configuration, the generated demonstration dataset, and complete applicant-to-sale examples.

The application is intentionally focused: it does not include Grafana, Prometheus, WhatsApp, or SMS integrations. Operational health is exposed through lightweight readiness endpoints and structured container logs. Public-form spam protection is a basic Redis-backed per-IP rate limit.

## What the application does

- Builds configurable public campaign pages with editable copy, images, form sections, draft/publish state, and duplication.
- Captures consented applications through a responsive, bilingual multi-step form.
- Scores leads from academic, financial, language, motivation, compatibility, and intent signals.
- Assigns leads to active advisors and enforces role-based access.
- Tracks profile changes, statuses, notes, recommendation jobs, purchases, refunds, and cancellations.
- Maintains a product/service catalog for recommendations and sales.
- Shows acquisition, qualification, campaign, recommendation, and conversion summaries.
- Uses an optional OpenAI-compatible local model endpoint for recommendations, with a deterministic rules fallback.
- Centralizes organization name, language, currency, timezone, consent copy, domain lists, and scoring configuration.

## Roles

| Role | Access |
| --- | --- |
| `admin` | Full CRM, settings, advisor access, deletion, and system information |
| `manager` | Dashboard, all leads, assignments, products, campaigns, and sales workflows |
| `sales_agent` | Assigned leads, products, campaign viewing, notes, recommendations, and sales |

Keycloak is the identity provider. Installation creates only the configured initial administrator. Additional users, roles, temporary passwords, account status, and password-assistance requests are managed from the CRM **Users** page; eligible sales advisors are synchronized automatically with the assignment engine.

## Architecture

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Web UI | React 19, Vite, React Router | Authenticated CRM and public campaign forms |
| API | FastAPI, Pydantic, SQLAlchemy | Validation, permissions, business workflows, OpenAPI |
| Database | PostgreSQL 17 | CRM, identity, consent, history, settings, and sales data |
| Queue | Redis 7, RQ | Rate limiting and asynchronous recommendations |
| Identity | Keycloak 26 | OIDC login, roles, users, and sessions |
| Edge | Nginx | Static frontend, API/auth proxying, uploaded media |
| AI (optional) | OpenAI-compatible endpoint | Product recommendations with rules fallback |

All services are orchestrated by Docker Compose. The browser reaches the stack through port `3000`; PostgreSQL, Redis, and the backend network are not published directly.

## Quick start

Requirements:

- Ubuntu host
- Docker Engine with the Compose plugin
- 8 GB RAM and 15 GB free disk for the core stack
- A DNS name and TLS reverse proxy for an Internet-facing deployment

```bash
./scripts/preflight.sh
./scripts/install.sh
```

The installer creates `.env`, generates secrets, builds the stack, applies migrations, creates required singleton configuration, configures Keycloak, and runs smoke tests.

Open the value configured as `PUBLIC_URL` and sign in with `INITIAL_ADMIN_USERNAME` and the generated/configured `INITIAL_ADMIN_PASSWORD`.

Common commands:

```bash
make help         # List the main Make targets
make status       # Service and endpoint status
make logs         # Follow application logs
make test         # Backend and frontend QA
make smoke        # End-to-end API workflow
make platform-test # Complete QA and live role/CRM workflows
make demo-data    # Persistent realistic dataset for the guided product tour
make backup       # PostgreSQL and uploads backup
make update       # Backup, rebuild, migrate, and validate
make down         # Stop services while preserving data volumes
```

## Installation modes

### Interactive installation

```bash
./scripts/install.sh
```

The installer asks for the public URL and whether local AI should be enabled. It installs missing Ubuntu packages and Docker when necessary, generates `.env`, runs QA, starts the stack, configures Keycloak, waits for readiness, and runs smoke tests.

### Non-interactive installation without AI

```bash
./scripts/install.sh \
  --public-url http://192.168.1.50:3000 \
  --without-ai
```

### Non-interactive installation with local AI

```bash
./scripts/install.sh \
  --public-url https://crm.example.org \
  --with-ai
```

Use a different OpenAI-compatible LM Studio URL when required:

```bash
./scripts/install.sh \
  --public-url https://crm.example.org \
  --with-ai \
  --lm-studio-url http://host.docker.internal:1234/v1
```

`--skip-tests` skips pre-deployment QA and is intended only for exceptional recovery or controlled CI scenarios. The installer also accepts a public URL as a positional argument for backward compatibility.

Installation logs are written to `logs/install-YYYYMMDD-HHMMSS.log`.

## First run and example data

After installation:

```bash
make status
make demo-data
```

The demo loader creates clearly marked, persistent example users, products, campaigns, leads, notes, recommendations, assignments, and sales. It is idempotent: rerunning it updates its own `demo_*`, `[Demo]`, `demo-*`, and `demo.*@example.org` records without changing unrelated real records.

The script prints new temporary passwords for the demo manager and advisors. See [USER_GUIDE.md](USER_GUIDE.md#8-load-a-complete-example-dataset-automatically) for the complete guided tour and removal order.

## Stop, reset, and uninstall

These commands have very different data-loss behavior:

| Command | Containers | Database and uploads | Images | `.env`, logs, backups | Scope |
| --- | --- | --- | --- | --- | --- |
| `make down` | Stops and removes current Compose containers | Preserved | Preserved | Preserved | Current project |
| `make clean` | Stops and removes current Compose containers | **Deleted** with current project volumes | Preserved | Preserved | Current project |
| `make uninstall` | Removes matching Tawjeeh containers | **Deleted** from all matching Tawjeeh volumes | Removes Tawjeeh images | Asks separately | All Docker resources whose names identify them as Tawjeeh |

### Full uninstall procedure

Create and copy a backup to storage outside this project before uninstalling:

```bash
make backup
./scripts/uninstall.sh
```

The same operation is available through:

```bash
make uninstall
```

The uninstall script is intentionally interactive. It first asks whether to continue with the full reset. If confirmed, it:

1. Finds current and legacy Tawjeeh Compose projects.
2. Stops and removes matching containers and orphans.
3. Deletes matching Docker volumes, including PostgreSQL, Redis, and uploaded-media data.
4. Removes matching Docker networks and Tawjeeh-built images.
5. Asks whether `.env`, generated secret backups, logs, and local backup files should also be deleted.

The operation cannot recover deleted Docker volumes. Selecting deletion of local backups also removes the easiest recovery copy, so store required backups outside the repository first.

Run the script normally first. If Docker access is denied and the script instructs you to do so, use:

```bash
sudo ./scripts/uninstall.sh
```

The uninstall script does **not** delete the source-code directory, uninstall Docker Engine, or remove a host-installed LM Studio runtime, model cache, or its systemd services. After a full reset, reinstall with:

```bash
./scripts/install.sh
```

## Complete Make target reference

| Target | Purpose and important behavior |
| --- | --- |
| `make help` | Print the main command list. |
| `make validate` | Validate required files, shell and Python syntax, version consistency, environment references, and basic secret patterns. |
| `make preflight` | Check the Ubuntu host, resources, ports, architecture, and required DNS resolution. |
| `make install` | Run the interactive installer. Use `scripts/install.sh` directly for flags. |
| `make uninstall` | Run the destructive, interactive full Tawjeeh Docker reset. |
| `make repair-docker` | Attempt to restart Docker socket activation and verify the daemon. |
| `make ai-install` | Install and start the configured local LM Studio model and Docker-only proxy. |
| `make up` | Build and start the application stack in the background. |
| `make build` | Pull build bases and rebuild application images without starting the stack. |
| `make down` | Stop/remove current Compose containers while preserving named volumes. |
| `make restart` | Restart current Compose services. |
| `make ps` | Display Compose service state. |
| `make status` | Display containers, HTTP readiness, Keycloak discovery, and local AI status. |
| `make logs` | Follow the main backend, worker, frontend, and Keycloak logs. |
| `make test` | Run backend lint/tests/coverage and frontend install/lint/tests/build. |
| `make lint` | Run backend and frontend lint-only workflows. |
| `make format` | Apply Ruff formatting to backend application and test files. This modifies source files. |
| `make smoke` | Run a live administrator API workflow and remove its temporary product, campaign, and lead. |
| `make platform-test` | Run the complete local QA and live multi-role platform suite with cleanup. |
| `make demo-data` | Create or refresh persistent guided-tour business data and demo staff. |
| `make seed` | Create only required singleton database rows; it does not create demonstration business data. |
| `make backup` | Back up both databases, uploads, `.env`, and checksums to a timestamped directory. |
| `make restore BACKUP_DIR=/absolute/path` | Interactively replace CRM/Keycloak databases and uploads from a backup. |
| `make update` | Validate, test, back up, pull/build, migrate, deploy, smoke-test, and report status. |
| `make diagnose` | Write a timestamped host, Docker, readiness, AI, and recent-log report. |
| `make clean` | **Destructive:** remove the current Compose project and its named volumes. |

## Complete Bash script reference

All direct commands below can be run from the repository root. Most scripts resolve the project root automatically, but running them from the repository keeps generated output predictable.

### Installation and lifecycle scripts

#### `scripts/preflight.sh`

Checks Ubuntu, architecture, CPU, memory, disk, required ports, and DNS before installation.

```bash
./scripts/preflight.sh
./scripts/preflight.sh --with-ai
./scripts/preflight.sh --skip-ports
./scripts/preflight.sh --with-ai --skip-ports
```

- `--with-ai` raises the minimum checks to 16 GB RAM and 40 GB free disk and checks ports `1234` and `1235`.
- `--skip-ports` is for an existing installation whose services already occupy their ports.

#### `scripts/install.sh`

Installs and deploys Tawjeeh. Supported options:

```text
--public-url URL
--with-ai
--without-ai
--lm-studio-url URL
--skip-tests
-h, --help
```

Run `./scripts/install.sh --help` for examples. Installation targets Ubuntu and may use `sudo` to install system packages, Docker, and system services.

#### `scripts/generate-env.sh`

Creates or refreshes `.env` from `.env.example`:

```bash
./scripts/generate-env.sh
./scripts/generate-env.sh https://crm.example.org
```

It validates `PUBLIC_URL`, generates values whose template is `CHANGE_ME`, preserves existing non-placeholder values, and creates `.env.backup-YYYYMMDD-HHMMSS` before replacing an existing file. The installer normally calls this script; manual use is mainly for controlled configuration changes.

#### `scripts/update.sh`

Performs the production update workflow:

```bash
./scripts/update.sh
./scripts/update.sh --skip-tests
```

It validates and tests the current source, creates a backup, performs a fast-forward Git pull when `.git` exists, validates/tests again, pulls infrastructure images, rebuilds the application, runs migrations and bootstrap configuration, waits for readiness, runs smoke tests, and writes `logs/update-YYYYMMDD-HHMMSS.log`.

`--skip-tests` reduces safety and should be used only when the test result is already known from the same source revision.
Use `./scripts/update.sh --help` to display its supported option.

#### `scripts/uninstall.sh`

Runs the interactive full reset described in [Stop, reset, and uninstall](#stop-reset-and-uninstall):

```bash
./scripts/uninstall.sh
```

It has no non-interactive flag by design.

#### `scripts/repair-docker.sh`

Attempts to recover Docker Engine through systemd socket activation, waits up to 30 seconds, then runs `docker info`:

```bash
./scripts/repair-docker.sh
```

It may request `sudo`. Use it when installation or operational commands report that the Docker daemon is unavailable.

#### `scripts/install-lmstudio.sh`

Installs LM Studio `llmster`, downloads and loads the configured model, and creates host systemd services on ports `1234` and `1235`:

```bash
AI_MODEL="llama-3.2-3b-instruct" ./scripts/install-lmstudio.sh
```

Run it as a regular Ubuntu user with `sudo` access, not from a direct root login. It requires at least 16 GB RAM and 25 GB free space for the selected runtime/model. The Docker-facing proxy binds only to the Docker bridge gateway.

### Runtime and troubleshooting scripts

#### `scripts/status.sh`

Shows container state and checks frontend, API, Keycloak, and local model endpoints:

```bash
./scripts/status.sh
```

#### `scripts/logs.sh`

Follows the default operational logs or selected Compose services:

```bash
./scripts/logs.sh
./scripts/logs.sh backend worker
./scripts/logs.sh postgres redis keycloak
```

Press `Ctrl+C` to stop following logs.

#### `scripts/diagnose.sh`

Writes a diagnostic report containing host resources, Docker details, service state, readiness, local-AI reachability, and recent main-service logs:

```bash
./scripts/diagnose.sh
./scripts/diagnose.sh /tmp/tawjeeh-diagnostic.txt
```

Review the report before sharing it because application logs can contain operational identifiers.

#### `scripts/compose.sh`

Selects an available Docker command, loads project helpers, and passes all arguments to Docker Compose:

```bash
./scripts/compose.sh ps
./scripts/compose.sh logs --tail=100 backend
./scripts/compose.sh up -d
```

This is an advanced wrapper used by the Makefile. Prefer documented Make targets for normal operations.

#### `scripts/wait-for.sh`

Polls an HTTP endpoint until it succeeds or a timeout is reached:

```bash
./scripts/wait-for.sh URL [TIMEOUT_SECONDS]
./scripts/wait-for.sh http://127.0.0.1:3000/healthz 240
```

It is primarily an internal installer, restore, and update helper.

### Data, recovery, and demonstration scripts

#### `scripts/backup.sh`

Creates compressed CRM and Keycloak database dumps, an uploaded-media archive, an `.env` snapshot, and SHA-256 checksums:

```bash
./scripts/backup.sh
./scripts/backup.sh /absolute/backup/destination
```

The default location is `backups/YYYYMMDD-HHMMSS`. Backup directories are restricted against group/other access, but they contain secrets and personal data and must still be encrypted or protected when copied elsewhere.

#### `scripts/restore.sh`

Restores a backup and **replaces** the current CRM database, Keycloak database, and uploaded media:

```bash
./scripts/restore.sh /absolute/path/to/backup
make restore BACKUP_DIR=/absolute/path/to/backup
```

The script validates available checksums, requires the exact confirmation word `RESTORE`, stops dependent services, restores data, starts the stack, waits for readiness, and runs smoke tests. It uses the current `.env`; `env.snapshot` is included for disaster recovery but is not copied automatically.

#### `scripts/demo-data.sh`

Creates or refreshes the persistent guided-tour dataset:

```bash
./scripts/demo-data.sh
./scripts/demo-data.sh --yes
```

- Default mode asks for confirmation.
- `--yes` is intended for a reviewed non-interactive run.
- It first tries the initial administrator credentials from `.env` and securely prompts if the password changed.
- Automation can set process-only `TAWJEEH_ADMIN_USERNAME` and `TAWJEEH_ADMIN_PASSWORD` values.
- Demo staff passwords are reset and printed once on every run.
- `-h` and `--help` print usage without requiring an installed `.env`.

#### `scripts/smoke-test.sh`

Runs a live administrator authentication and CRM flow covering health, security headers, product/campaign creation, public submission, scoring, notes, status, purchase conversion, authorization, and system information:

```bash
./scripts/smoke-test.sh
```

Temporary CRM records are removed by an exit trap.

### Quality-assurance scripts

#### `scripts/validate-source.sh`

Runs fast source-integrity checks without deploying the application:

```bash
./scripts/validate-source.sh
```

It validates required paths, every project shell script, Python syntax, version alignment, Compose environment references, basic secret patterns, and executable permissions.

#### `scripts/test.sh`

Runs isolated backend/frontend QA through Docker:

```bash
./scripts/test.sh
./scripts/test.sh --lint-only
./scripts/test.sh --backend-only
./scripts/test.sh --frontend-only
```

The full mode includes Ruff, Python compilation, Pytest branch coverage, ESLint, Vitest, and a production Vite build.
`-h` and `--help` print the supported modes.

#### `scripts/platform-test.sh`

Runs the complete source QA and persistent-stack role/CRM verification:

```bash
./scripts/platform-test.sh
./scripts/platform-test.sh --live-only
./scripts/platform-test.sh --start
```

- `--live-only` skips isolated source, backend, and frontend QA.
- `--start` builds and starts the stack before live tests.
- Generated test identities and data use `qa_*` markers and are removed on success or failure.
- `-h` and `--help` print usage without running the suite.

### Internal shell helpers

These files are required parts of the installation but are not normal administrator commands:

| Script | Internal responsibility |
| --- | --- |
| `scripts/lib/common.sh` | Shared `.env`, Docker selection, Compose, error, and version helpers. It is sourced by operational scripts. |
| `scripts/lib/docker-daemon.sh` | Shared systemd Docker-daemon recovery function used by installation and repair. |
| `infra/postgres/init-multiple-databases.sh` | PostgreSQL container initialization for separate CRM and Keycloak databases/users. |
| `frontend/docker-entrypoint.d/40-runtime-config.sh` | Generates browser-visible frontend runtime configuration when the frontend container starts. |

## Configuration

Infrastructure and secrets live in `.env`; copy `.env.example` only for manual setup. Never commit `.env`.

Important variables:

| Variable | Purpose |
| --- | --- |
| `PUBLIC_URL` | Browser-visible origin; also used for OIDC and CORS |
| `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD` | First Keycloak administrator |
| `*_DB_*`, `REDIS_PASSWORD` | Database and queue credentials |
| `SECRET_KEY` | Application secret generated during installation |
| `PUBLIC_RATE_LIMIT_PER_MINUTE` | Basic per-IP public submission limit |
| `MAX_UPLOAD_MB`, `ALLOWED_IMAGE_TYPES` | Managed image upload policy |
| `AI_ENABLED` | Enables the model call; rules remain available when disabled |
| `LM_STUDIO_BASE_URL`, `LM_STUDIO_API_TOKEN` | OpenAI-compatible model endpoint |
| `AI_MODEL` | Model identifier sent to the endpoint |
| `AI_TIMEOUT_SECONDS`, `AI_REASONING_EFFORT` | Recommendation request behavior |

Organization name, default language, currency, timezone, and consent text are edited in **Settings** instead of source code. Campaign marketing copy and form sections are edited per campaign. Products are created through the catalog; no sample business data is seeded.

### Optional local AI

The CRM works without a model by setting `AI_ENABLED=false`; recommendation jobs use the rules fallback. To install the configured `AI_MODEL` in LM Studio on a supported Ubuntu host:

```bash
AI_MODEL="llama-3.2-3b-instruct" make ai-install
```

The model endpoint remains bound to localhost and a Docker-only bridge proxy. Select a model appropriate for the host’s memory and disk capacity.

## Security and data handling

- OIDC authorization code flow with Keycloak roles and server-side JWT verification.
- No direct-password grant in the browser application.
- Role checks on all private API routes and assignment checks for sales agents.
- Explicit consent, consent timestamp, and consent text version stored with every public lead.
- Basic Redis per-IP throttling on public submissions; it fails open if Redis is temporarily unavailable.
- Uploaded images are allow-listed by MIME type, size-limited, renamed, and served from managed storage.
- Request IDs, safe generic 500 responses, and `Server-Timing` headers aid diagnosis without a monitoring stack.
- Containers run on separated frontend/backend networks; application runtime uses a non-root user.

For an Internet-facing deployment, terminate TLS at a reverse proxy, restrict host firewall rules, rotate generated secrets, configure backups, and review the rate limit for expected campaign traffic.

## Development and QA

Source validation:

```bash
make validate
```

Full isolated QA:

```bash
make test
```

This runs Ruff, Python compilation, backend tests with branch coverage, ESLint, Vitest, and a production Vite build. The end-to-end smoke test creates temporary product/campaign/lead records and removes them on exit:

```bash
make smoke
```

The comprehensive platform suite runs source validation, backend coverage,
frontend lint/tests/build, and more than 130 live assertions across Keycloak,
user lifecycle management, self-service passwords, role permissions, advisor
assignment, settings, media, products, campaigns, public applications, lead
history, recommendations, purchases, dashboards, system information, and
deletion policies:

```bash
make platform-test
./scripts/platform-test.sh --live-only  # Skip isolated source/unit QA
./scripts/platform-test.sh --start      # Build/start the stack first
```

All live test data uses isolated `qa_*` identifiers. An exit trap restores
settings and removes generated identity, CRM, media, and audit records on both
success and failure.

API documentation is available to a running installation at `/api/docs`. Health checks are:

- `/api/v1/health/live` — process liveness
- `/api/v1/health/ready` — PostgreSQL and Redis readiness

## Data operations

```bash
./scripts/backup.sh
./scripts/restore.sh /absolute/path/to/backup-directory
./scripts/diagnose.sh
```

See the complete script reference above for destination arguments, restore confirmation, checksum behavior, sensitive contents, and diagnostic-report handling. Test restoration regularly and copy backups off-host according to the organization’s retention policy.

## Repository layout

```text
backend/       FastAPI app, migrations, schemas, services, and tests
frontend/      React application, public campaign UI, and component tests
infra/         Keycloak and PostgreSQL bootstrap configuration
scripts/       Install, update, backup, diagnostics, QA, and smoke workflows
USER_GUIDE.md  Beginner concepts, roles, first-use setup, demo tour, and daily workflows
docker-compose.yml
```

License: see [LICENSE](LICENSE).
