"""Load repository settings once, before provider imports. Never print secret values."""

import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().with_name(".env")
PROCESS_KEYS = frozenset(os.environ)


def load_settings(path):
    if not path.is_file():
        return "absent"
    with path.open("rb") as stream:
        prefix = stream.read(3)
    encoding = (
        "utf-16" if prefix.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    )
    loaded = load_dotenv(path, override=False, encoding=encoding)
    return encoding if loaded else "empty or disabled"


ENV_STATE = load_settings(ENV_FILE)


def base_url():
    url = (
        (
            os.getenv("LANGFUSE_BASE_URL")
            or os.getenv("LANGFUSE_HOST")
            or "https://cloud.langfuse.com"
        )
        .strip()
        .rstrip("/")
    )
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid Langfuse URL")
    if parsed.hostname.endswith(".langfuse.com"):
        if parsed.scheme != "https" or parsed.port not in (None, 443):
            raise ValueError("Expected Langfuse Cloud HTTPS")
        # The SDK supplies both the REST and OTLP paths, including /api/public.
        if parsed.path in (
            "",
            "/api/public",
            "/api/public/otel",
            "/api/public/otel/v1/traces",
        ):
            return "https://" + parsed.hostname
        raise ValueError("Use the Langfuse project region origin")
    return url
