# Tawjeeh CRM — Complete Soutenance Guide

*A beginner-friendly guide to the purpose, architecture, technologies, deployment, tradeoffs, and likely presentation questions.*

## How to use this guide

Start with the purpose and architecture, then learn the lead journey and tool choices. Finish by practicing the question-and-answer section. The explanations of why alternatives were not selected are reasoned engineering tradeoffs based on the repository configuration; they are not necessarily quotations from the original authors.

# 1. The project in one minute

**Tawjeeh CRM is a self-hosted lead acquisition and guidance-sales system for education or advisory organizations.** It lets an organization publish campaign pages, receive applicant information and consent, qualify applicants, assign advisors, recommend services, and follow the relationship through to a sale.

Without a central system, this work can be scattered across web forms, spreadsheets, email, and private notes. That makes it hard to know who owns a lead, whether consent was recorded, why someone was prioritized, what was recommended, and whether the campaign produced sales.

Tawjeeh brings these steps into one workflow and stores the records centrally.

**Main journey:** Campaign page → application form → lead record → score → advisor assignment → recommendation → follow-up → purchase/refund/cancellation.

### Short presentation pitch

> “Tawjeeh CRM is a self-hosted platform that manages the journey from an education campaign to a sale. It captures applicants through configurable public pages, records consent, scores and assigns leads to advisors, recommends services, and tracks follow-up and purchases. Its architecture combines a React interface, FastAPI business API, PostgreSQL database, Keycloak identity service, and Redis-backed background jobs, deployed together with Docker Compose. AI recommendations are optional and have a deterministic fallback.”

# 2. What problem does it solve?

A manual process often looks like this: publish a form, copy submissions into a spreadsheet, distribute rows to advisors, record contact attempts in personal notes, and calculate results manually later. The result can be duplicate or inconsistent records, unclear ownership, weak consent evidence, lost follow-up, and slow reporting.

Tawjeeh centralizes the work:

- Campaign managers create configurable public pages and forms.
- Applicants submit structured information and consent.
- The backend scores and assigns each lead.
- Advisors update lead status, add notes, and record purchases.
- Product recommendations and sales remain associated with the lead.
- Dashboards summarize acquisition, qualification, and conversion.

The project is intentionally focused. The README says it does not include Grafana, Prometheus, WhatsApp, or SMS integrations. It uses health/readiness endpoints and container logs for operational visibility, and basic Redis-backed per-IP rate limiting for public forms.

# 3. Architecture from scratch

## What architecture means

Architecture is a map of the major parts of a system and how they communicate. In this project, the browser interface, API, database, identity provider, queue/worker, and reverse proxy have separate jobs.

## High-level map

    Applicant/advisor browser
              |
       public port 3000
              v
       Nginx / frontend container
       |          |           |
       |          |           +--> /auth/ --> Keycloak
       |          +--------------> /api/  --> FastAPI backend
       +-------------------------> /media/ --> backend media route
       +-------------------------> other paths: React files

       FastAPI --> PostgreSQL (permanent CRM/identity records)
       FastAPI --> Redis (rate-limit counters and job queue)
       Redis queue --> RQ worker --> optional AI endpoint
       FastAPI validates login tokens using Keycloak signing keys

Only the frontend service publishes a host port: host port 3000 maps to Nginx port 80. PostgreSQL and Redis are not published directly to the host. Docker Compose connects services on internal networks.

## Advisor page request, step by step

1. The browser downloads the React app from Nginx.
2. The advisor signs in through Keycloak using OpenID Connect (OIDC).
3. The browser sends its access token with API requests.
4. Nginx forwards /api requests to FastAPI.
5. FastAPI verifies the token signature, issuer, and application identity.
6. The backend checks roles and, for sales agents, lead ownership.
7. SQLAlchemy reads the needed records from PostgreSQL.
8. FastAPI returns JSON and React renders the page.

The browser interface can hide controls for convenience, but it is not the security boundary. Permissions must be checked in the backend because browser code can be inspected or changed.

## Applicant submission, step by step

1. Applicant opens a published public campaign page.
2. Browser obtains page/form configuration from the public API.
3. Applicant enters details and gives consent.
4. API validates the request and confirms that the page is active and published.
5. Redis-backed rate limiting checks repeated requests from the IP.
6. Backend calculates the lead score, assigns an active advisor, and stores the lead in PostgreSQL.
7. Backend places a recommendation job on the Redis/RQ queue.
8. The separate worker generates and saves recommendations.
9. Advisor sees the lead and follows up.

## Why a worker is useful

AI/network calls may take seconds or fail. If every public form submission waited for a model, applicants would face delays and model outages could disrupt lead capture. A queue lets the API return while another process performs the slower work. The interface can show recommendation status as processing, complete, or failed.

# 4. Every main tool and its job

## User interface

### React 19
**Generally:** JavaScript library for building interactive interfaces from reusable components.
**Here:** Renders the dashboard, leads, lead detail, products, campaigns, users, account, chat, and public form.
**Why:** Many interactive pages benefit from reusable components. Vue or Angular could also build the interface; React is the project's chosen ecosystem.

### Vite
**Generally:** Frontend development server and production build tool.
**Here:** Serves the app during development and turns it into static files for production. The frontend image copies its build output into Nginx.
**Why:** A simple fast build fits a static single-page app. Webpack or a full server-rendered framework could work, but this project does not require server rendering.

### React Router
**Generally:** Maps browser URLs to interface screens without reloading the entire site.
**Here:** Connects CRM routes and public landing pages and supports protected routes.
**Why:** The project has multiple screens in one web app. Separate server-rendered pages would be another valid approach.

### Axios
**Generally:** JavaScript HTTP client for sending requests to web APIs.
**Here:** Frontend communicates with FastAPI endpoints under /api/v1.
**Why:** It centralizes API request handling. Browser fetch could do the same job; Axios is a convenience choice.

## Backend

### Python 3.12
**Generally:** General-purpose programming language widely used for web services and data work.
**Here:** Implements API/business logic, scoring, assignment, AI integration, background jobs, and configuration scripts.
**Why:** Readable business rules and mature web/AI libraries. Node.js could also run the API; Python is the chosen backend ecosystem.

### FastAPI
**Generally:** Python framework for HTTP APIs.
**Here:** Implements versioned endpoints for leads, users, products, campaigns, sales, dashboards, public submissions, and health. OpenAPI docs are exposed at /api/docs.
**Why:** Typed endpoints and automatic API documentation fit a service used by a separate frontend. Django REST Framework is more full-featured; Flask is lighter but requires more structure to be assembled.

### Pydantic
**Generally:** Validates input data using Python types and constraints.
**Here:** Checks API request/response shapes before business logic processes them.
**Why:** Integrates with FastAPI and supports consistent validation and generated API documentation. Manual validation would duplicate logic.

### SQLAlchemy
**Generally:** Python database toolkit and ORM; maps database rows to program objects.
**Here:** Models and queries for leads, campaigns, products, purchases, agents, and related records.
**Why:** Provides structured database access while retaining SQL control. Direct SQL or Django ORM are alternatives.

### Uvicorn
**Generally:** ASGI server that runs Python web applications.
**Here:** Starts FastAPI inside the backend container on internal port 8000.
**Why:** FastAPI is an ASGI app; Uvicorn is a common ASGI server. Nginx is still the public-facing proxy.

### Alembic
**Generally:** Versioned database schema migration tool.
**Here:** A dedicated Compose service runs Alembic migrations before the API starts.
**Why:** Keeps database changes repeatable and versioned instead of requiring manual changes on every installation.

## Data and jobs

### PostgreSQL 17
**Generally:** Relational database that stores related records in tables and supports transactions and constraints.
**Here:** Permanent CRM data, consent, history, products, recommendations, purchases, and a separate Keycloak database.
**Why:** CRM entities have clear relationships. SQLite is simpler for local use/tests but not the intended multi-user production database. MySQL is another valid relational option.

### Redis 7.4
**Generally:** Fast key/value data store often used for counters, caching, and queue data.
**Here:** Stores rate-limit counters and RQ job/queue data; Compose configures a password and append-only persistence.
**Why:** These are small, frequent operational values. PostgreSQL remains the source of truth for CRM records. PostgreSQL could also hold jobs/counters, but that would mix transient operations with business records.

### RQ (Redis Queue)
**Generally:** Python background job system using Redis and worker processes.
**Here:** Queues product recommendation tasks; a separate worker consumes the jobs.
**Why:** Simple for this job and reuses Redis. Celery provides more complex routing/scheduling capabilities but adds operational concepts. Running recommendations synchronously would make API requests wait.

## Identity and edge routing

### Keycloak 26
**Generally:** Identity and access-management server for users, login, roles, and standard authentication protocols.
**Here:** Performs login/session management and issues OIDC tokens. FastAPI verifies tokens and checks roles. Setup scripts configure realm/client and initial admin.
**Why:** Authentication is security-sensitive. A dedicated identity server avoids building password management and login protocols from scratch. A managed identity provider is another option but makes identity dependent on an external service; custom auth puts more security responsibility on the app team.

### Nginx
**Generally:** Web server and reverse proxy; receives requests and forwards them to the right internal service.
**Here:** Serves React files; routes /api to FastAPI, /auth to Keycloak, and /media to the backend. It adds browser security headers and is the only Compose service publishing a host port.
**Why:** Lightweight, widely used, and able to serve static files and proxy APIs. Caddy, Traefik, or a cloud gateway could do this too. Public Internet deployment still needs TLS; the README expects a DNS name and TLS reverse proxy.

## Packaging and deployment

### Docker
**Generally:** Packages software and dependencies into images that run as isolated containers.
**Here:** Separate containers run the frontend, API, database, Redis, Keycloak, worker, and one-shot setup/migration jobs. Backend runtime uses a non-root user.
**Why:** Makes service versions and runtime environments more consistent. Installing all services directly on the host is possible but requires more manual setup.

### Docker Compose
**Generally:** Describes and starts a set of containers, networks, volumes, and health checks.
**Here:** docker-compose.yml defines all runtime services, dependencies, persistent data volumes, networks, and port 3000.
**Why:** The target is one Ubuntu server and a manageable number of services. Kubernetes targets larger multi-node orchestration and would add significant operational complexity for this deployment. If scale/availability needs changed, reconsider it.

### Ubuntu and Bash
**Generally:** Ubuntu is Linux; Bash is a shell and scripting language used to automate system tasks.
**Here:** The installer checks the host, installs prerequisites/Docker, creates environment config, validates Compose, runs QA, starts services, waits for readiness, and runs smoke checks.
**Why:** The repository standardizes deployment on an Ubuntu host. The installer is not intended to run natively in Windows PowerShell.

## Optional AI

### LM Studio and compatible model endpoint
**Generally:** LM Studio can run language models locally and expose an OpenAI-compatible API.
**Here:** Optional model endpoint (configured by default with llama-3.2-3b-instruct) suggests products based on lead and catalog context. The system validates suggestions and falls back to deterministic rules.
**Why:** The feature can work with a local/compatible endpoint without locking the app to one cloud provider, and the CRM remains usable if AI fails. A hosted AI API reduces local hardware needs but adds vendor cost, network dependency, and data-transfer considerations. A rules-only system is predictable but less flexible.
**Important deployment detail:** The main installer configures the endpoint but explicitly does not install LM Studio automatically. Local LM Studio setup is separate, or an existing compatible endpoint can be configured. Do not claim the model was deployed unless you verified that it was running in the presentation environment.

# 5. How the business workflow works

## Lead score
The score is a deterministic weighted formula, not an ML prediction. Its six factors are:

| Factor | Signal |
| --- | --- |
| Academic | Academic score scaled from 20 |
| Budget | Configured budget tiers |
| Language | French/English CEFR level |
| Motivation | Text length and selected urgency terms |
| Compatibility | Program and financing/budget signals |
| Intent | Buying-intent terms and contact details |

Default weights are academic 25, budget 20, language 15, motivation 15, compatibility 15, and intent 10, totalling 100. Settings can change the configuration. The backend stores factor breakdown with the total.

The score should be described as a prioritization aid, not an objective judgment of a person. Its factors should be reviewed for fairness and relevance.

## Advisor assignment
Assignment is strict round robin: active advisors are ordered by username; the system remembers the last selected advisor and picks the next, wrapping at the end. A database row lock helps prevent conflicting selections during simultaneous submissions. It does not balance by workload or specialization.

## Recommendation and sale
The worker loads a lead and active products, marks the task as processing, calls the configured AI service if available, validates suggestions against the catalog, or uses rules fallback. It saves ranked suggestions and source/version information. Advisors can then follow up, change lead status, write notes, and record purchase outcomes.

# 6. How the project is deployed

This is the repository's intended installation path, not proof that this particular copy has been installed on a production host.

## Host assumptions
The README targets Ubuntu with Docker Engine and the Compose plugin, recommends 8 GB RAM and 15 GB free disk for the core stack, and expects DNS plus TLS reverse proxy for an Internet-facing deployment.

## Installer sequence
Run:

    ./scripts/preflight.sh
    ./scripts/install.sh

The installer then broadly:

1. Checks for Ubuntu and host prerequisites.
2. Installs required packages and Docker if missing.
3. Validates source and runs preflight checks.
4. Generates a .env file containing public URL and secrets. It must not be committed or shared.
5. Validates Docker Compose configuration.
6. Runs backend and frontend QA by default unless explicitly skipped.
7. Pulls service images and builds app images.
8. Starts Compose services in dependency order.
9. Applies Alembic migrations, initializes required settings, and configures Keycloak.
10. Waits for frontend/backend health endpoints and runs smoke checks.
11. Writes timestamped installation logs under logs/.

Compose service roles:

| Service | Job |
| --- | --- |
| postgres | CRM and Keycloak relational databases |
| redis | Rate-limit counters and RQ queue |
| keycloak | Login, identity, and roles |
| keycloak-config | One-shot realm/client/role/initial-admin setup |
| migrate | Database schema upgrade |
| seed | Initial application settings/data |
| backend | FastAPI routes and business logic |
| worker | Runs queued recommendation jobs |
| frontend | Nginx serving React and proxying requests |
| backend-test | QA-only backend image/profile |

Docker volumes persist PostgreSQL, Redis, and uploads beyond container replacement. A volume is not a backup; backups should be stored off the host.

## Operational commands
- make help: list common commands.
- make status: show service/endpoint health.
- make logs: follow logs.
- make test / make smoke: automated QA and workflow checks.
- make demo-data: load marked example data.
- make backup: back up databases/uploads.
- make update: backup, rebuild/update, migrate, validate.
- make down: stop containers while retaining volumes.
- make clean: remove Compose volumes, which deletes stack data.
- make uninstall: remove Tawjeeh Docker resources through an interactive script.

## Deployment limitations
- Scripts target Ubuntu/Bash, not native Windows PowerShell.
- Internet-facing deployment needs HTTPS/TLS configuration.
- AI needs a working compatible model endpoint and suitable compute, but the CRM can run without it.
- This is single-host Compose, not a multi-node high-availability design.

# 7. Why these tools, not alternatives?

| Need | Selected choice | Tradeoff in this project |
| --- | --- | --- |
| Web interface | React | Vue/Angular are valid; React components suit the multi-screen app |
| Frontend build | Vite | Webpack or Next.js offer other features; server rendering is not required here |
| API | FastAPI | Django REST Framework is broader; Flask is smaller but needs more structure |
| Database | PostgreSQL | SQLite is easier but not for intended concurrent production use; MySQL is also viable |
| Authentication | Keycloak | External identity provider reduces operations but adds provider dependency; custom auth adds security burden |
| Background jobs | Redis + RQ | Celery is more capable but more complex; synchronous jobs block requests |
| Proxy | Nginx | Caddy/Traefik/cloud gateways are alternatives; Nginx is enough for this Compose setup |
| Deployment | Docker Compose | Kubernetes fits multi-node orchestration but is excessive for a single host |
| Recommendations | Optional AI + rules fallback | Hosted AI may add cost/data transfer; rules only is predictable but less flexible |
| Monitoring | Health endpoints + logs | Prometheus/Grafana provide metrics but add services and maintenance |

A strong answer: **“We selected tools for the current requirements: a maintainable single-host deployment, relational business data, standard authentication, asynchronous slow work, and an optional AI feature. Alternatives are valid if the scale or requirements change.”**

# 8. Security and reliability basics

- **Authentication** asks who the user is. Keycloak logs users in.
- **Authorization** asks what that user may do. FastAPI checks role and ownership.
- **OIDC** is a standard login protocol; **JWT** is a signed token containing identity/role claims.
- **Consent** is stored with the lead, including timestamp and text version.
- **Rate limiting** caps repeated requests per time window. If Redis errors, this implementation allows the request through, which preserves availability but weakens spam control temporarily.
- **Health checks** test whether services can respond and whether dependencies are ready.
- **Request IDs and logs** help operators trace failures. Internal stack details should not be returned to the browser.
- **Docker networks** keep database and Redis traffic internal; only Nginx publishes a host port.

# 9. Possible teacher questions and sample answers

### What problem does the project solve?
It replaces fragmented applicant tracking with one traceable flow from campaign form to advisor follow-up and sale.

### Who uses it?
Applicants use public forms. Sales agents handle assigned leads. Managers oversee campaigns, leads, products, and sales. Admins manage settings and users.

### Explain the architecture simply.
React is the browser UI, Nginx is the entry point, FastAPI applies business rules, PostgreSQL stores permanent data, Keycloak handles login/roles, and Redis plus an RQ worker handle rate limits and slower recommendation jobs. Compose runs the services together.

### Why do you need a backend if you have React?
The browser is not trusted for sensitive rules or database access. The backend validates inputs, checks permissions, calculates scores, assigns leads, and controls data access.

### What happens on an applicant submission?
The API validates the form and campaign, checks rate limiting, stores consent and applicant data, scores/assigns the lead, and queues recommendation work for the worker.

### Why PostgreSQL?
The records have relationships and need reliable transactions and constraints. PostgreSQL is a mature relational database suitable for this workload.

### Why Redis if you already have PostgreSQL?
PostgreSQL is the permanent source of truth. Redis handles short-lived counters and queue coordination efficiently, keeping transient workload separate from business records.

### Why a queue and worker?
A model call can be slow or unavailable. Background processing keeps form submission responsive and lets recommendations be retried/observed separately.

### Is the score AI-generated?
No. It is a deterministic weighted formula with six named factors and configurable weights. AI is optional for product recommendations.

### Is the scoring fair?
A transparent formula is easier to review but is not automatically fair. The organization should review factors and weights for unintended bias and treat the score as a prioritization aid.

### How are advisors assigned?
By round robin among active advisors, with saved state and a database row lock to reduce conflicts. It does not account for workload or specialization.

### How do you prevent agents from seeing each other's leads?
The backend checks token roles and assigned ownership on protected requests. Hiding UI links alone is not security.

### Why Keycloak?
It provides a dedicated standards-based identity service, avoiding an in-house password/login implementation. The backend still verifies tokens and enforces access.

### Why Nginx?
It serves static frontend files and routes API, authentication, and media requests through one public entry point.

### Why Compose instead of Kubernetes?
The current release targets one Ubuntu server and a small set of containers. Compose offers the necessary orchestration with less operational overhead. Kubernetes would make sense if multi-node scheduling and cluster-scale availability became requirements.

### How is it deployed?
The intended installation is on Ubuntu. Preflight checks the host; installer creates secrets/configuration, validates Compose, runs QA, builds/pulls images, starts dependencies, applies migrations, configures Keycloak, waits for health, then runs smoke checks.

### Does the installer install the AI model?
No. The main installer configures an endpoint but the script says local LM Studio installation is separate. Only claim deployment if you verified a working endpoint and model.

### What if AI is down?
Recommendation generation can use a deterministic rules fallback. Core lead capture and CRM operation do not require the model.

### What if Redis is down?
Queue functionality may be affected. Rate limiting fails open on Redis errors to avoid blocking submissions, so spam protection is temporarily weaker.

### How are database changes deployed?
Alembic migrations are versioned; the Compose migration service runs them before the backend starts.

### How do you back up?
The project provides a backup script for databases and uploads. Volumes alone are not backups; copies should be stored off-host and restore should be practiced.

### What are the limitations?
Single-host deployment, simple round-robin assignment, basic IP rate limiting, model-endpoint dependency for AI recommendations, and intentionally omitted messaging/metrics integrations.

### What would you improve?
Use actual user and operational evidence. Possible work includes stronger monitoring, automated TLS setup, workload-aware assignment, recommendation evaluation, and privacy/fairness review.

# 10. Suggested 7–10 minute presentation

1. **Problem and users (1 min):** spreadsheet fragmentation and user roles.
2. **Workflow (1 min):** campaign → lead → score → assignment → recommendation → sale.
3. **Architecture (2 min):** explain browser, Nginx, React, API, identity, database, queue/worker.
4. **Technical deep dive (2 min):** scoring/assignment or asynchronous recommendations.
5. **Deployment and security (1–2 min):** Ubuntu, Compose, token checks, consent, backups.
6. **Tradeoffs and limits (1 min):** why Compose, why optional AI, score/assignment limitations.
7. **Demo/conclusion:** show a submission reaching the CRM only if a running environment is available.

### Architecture explanation to memorize

> “The browser connects to Nginx on the public port. Nginx serves React and routes API and login traffic to internal services. FastAPI verifies Keycloak tokens, checks permissions, and applies business rules. PostgreSQL stores permanent records. Redis supports rate limiting and the job queue. A separate worker handles recommendations. Docker Compose runs and connects the services on Ubuntu.”

# 11. Quick glossary

- **API:** A defined way for programs to request data/actions from each other.
- **Backend:** Server-side code that validates requests and applies rules.
- **Frontend:** The part of the app shown in the browser.
- **Container:** An isolated process packaged with its dependencies.
- **Image:** A template used to create a container.
- **Volume:** Docker-managed persistent storage.
- **Reverse proxy:** Server that forwards requests to internal services.
- **ORM:** Maps programming objects to database tables.
- **Migration:** Versioned database schema change.
- **OIDC:** Standard protocol for user login.
- **JWT:** Signed token carrying identity/authorization claims.
- **Rate limit:** Maximum requests allowed over a time window.
- **Queue:** Work waiting to be processed.
- **Worker:** Background process that executes queued work.
- **Readiness check:** Test that a service is ready for normal traffic.
- **Fallback:** Alternative behavior used when the preferred method fails.

## Accuracy note

This guide reflects the repository README, Compose configuration, installer, and frontend/backend settings. Alternative-tool comparisons are reasoned tradeoffs. Verify actual server deployment, test results, AI availability, and organization-specific privacy/legal requirements against the environment used for the presentation.
