"""``python -m djai.lean.splitter_service`` -- one process, one model, one job at a time.

SPLITTER_KEY (required), PORT (8000), SPLITTER_WORK, SPLITTER_MAX_*, SPLITTER_KEEP_SECONDS, DJAI_STEM_WEIGHTS."""
from __future__ import annotations

import logging
import os

import uvicorn

from .config import Config
from .jobs import Jobs
from .model import Separator
from .web import create_app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    cfg = Config.from_env()
    uvicorn.run(create_app(cfg, Jobs(cfg, Separator)), host="0.0.0.0", port=int(os.environ.get("PORT", "8000")),
                access_log=False, workers=1)


if __name__ == "__main__":
    main()
