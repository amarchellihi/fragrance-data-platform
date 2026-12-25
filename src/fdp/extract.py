"""Extract: copy source files to the landing zone, byte for byte."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from pathlib import Path

from fdp.config import registry, settings


def landing_path(release: str, table: str) -> Path:
    return settings().landing_dir / release / f"{table}.csv"


def _download(url: str, attempts: int = 7) -> bytes:
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429:
                raise  # a 404 will not fix itself
            last: Exception = error
        except (urllib.error.URLError, TimeoutError) as error:
            last = error
        if attempt < attempts:
            time.sleep(min(2**attempt, 30))
    raise RuntimeError(f"giving up on {url} after {attempts} attempts") from last


def extract(release: str, tables: list[str] | None = None) -> list[Path]:
    """Download the files of a release. Pinned files never change, so existing ones are kept."""
    reg = registry()
    commit = reg.releases[release]
    paths = []
    for table in tables or list(reg.files):
        target = landing_path(release, table)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            content = _download(f"{reg.base_url}/{commit}/{reg.files[table].path}")
            # Write then rename: an interrupted download never looks like a complete file.
            partial = target.with_suffix(".part")
            partial.write_bytes(content)
            partial.replace(target)
        paths.append(target)
    return paths
