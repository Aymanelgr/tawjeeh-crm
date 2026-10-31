#!/usr/bin/env bash
set -Eeuo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "$ROOT_DIR/scripts/lib/common.sh"
cd "$ROOT_DIR"

MODE="all"
case "${1:-}" in
  "") ;;
  --lint-only) MODE="lint" ;;
  --backend-only) MODE="backend" ;;
  --frontend-only) MODE="frontend" ;;
  -h|--help)
    echo "Usage: $0 [--lint-only|--backend-only|--frontend-only]"
    exit 0
    ;;
  *) die "Unknown option: $1" ;;
esac

run_backend_tests() {
  echo "==> Building isolated backend QA image"
  compose build backend-test
  echo "==> Running backend lint and tests"
  compose run --rm --no-deps backend-test sh -ec '
    ruff check app tests
    python -m compileall -q app alembic tests
    pytest -q --cov=app --cov-branch --cov-report=term-missing --cov-report=xml:/tmp/coverage.xml
  '
}

run_backend_lint() {
  echo "==> Building isolated backend QA image"
  compose build backend-test
  compose run --rm --no-deps backend-test sh -ec 'ruff check app tests && python -m compileall -q app alembic tests'
}

run_frontend_tests() {
  echo "==> Running frontend clean install, lint, tests, and production build"
  docker_cmd run --rm \
    -v "$ROOT_DIR/frontend:/app" \
    -v tawjeeh_frontend_node_modules:/app/node_modules \
    -w /app node:22-alpine sh -ec '
      npm ci --no-audit --no-fund
      npm run lint
      npm test
      npm run build
    '
}

run_frontend_lint() {
  echo "==> Running frontend clean install and lint"
  docker_cmd run --rm \
    -v "$ROOT_DIR/frontend:/app" \
    -v tawjeeh_frontend_node_modules:/app/node_modules \
    -w /app node:22-alpine sh -ec '
      npm ci --no-audit --no-fund
      npm run lint
    '
}

case "$MODE" in
  all) run_backend_tests; run_frontend_tests ;;
  backend) run_backend_tests ;;
  frontend) run_frontend_tests ;;
  lint) run_backend_lint; run_frontend_lint ;;
esac

echo "QA command completed successfully."
