"""Lab credentials, read from environment variables or a local .env file.

Copy .env.example to .env in the repository root and fill in the values.
The .env file is ignored by git, so passwords never end up in the repository.
"""
import os
from pathlib import Path

_env = Path(__file__).resolve().parent.parent / ".env"
if _env.exists():
    for line in _env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())

IOS_USERNAME = os.getenv("IOS_USERNAME", "admin")
IOS_PASSWORD = os.getenv("IOS_PASSWORD", "")
IOS_SECRET = os.getenv("IOS_SECRET", IOS_PASSWORD)
