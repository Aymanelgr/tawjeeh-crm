from __future__ import annotations

from rq import Worker

from app.core.logging import configure_logging
from app.services.queue import get_ai_queue, get_redis


def main() -> None:
    configure_logging()
    worker = Worker([get_ai_queue()], connection=get_redis(), name="tawjeeh-ai-worker")
    worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
