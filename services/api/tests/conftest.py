"""Put the API package on sys.path before test modules import it.

The app modules are imported as `auth`, `db`, and the routers. That is the
layout `uvicorn --app-dir services/api` uses. The insert lives here so those
imports can sit at the top of each test module.
"""

from __future__ import annotations

import sys
from pathlib import Path

from dotenv import load_dotenv

_TESTS_DIR = Path(__file__).resolve().parent
_API_DIR = _TESTS_DIR.parent
# API first, then this directory, so `postgres_url` resolves here and `auth`
# still resolves in the API directory. This directory has no module that
# shares a name with an API module.
if str(_API_DIR) not in sys.path:
    sys.path.insert(0, str(_API_DIR))
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

# Credentials come from the environment (PB-119), so the suite loads the same
# gitignored .env the app loads in `main.py`. `load_dotenv` does not override an
# existing variable, so CI's step `env:` still wins.
load_dotenv(_API_DIR.parents[1] / ".env")
