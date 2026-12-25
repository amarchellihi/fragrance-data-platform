from pathlib import Path

import pytest

from fdp import config, extract
from fdp.warehouse import DuckDBWarehouse

HEALTHY = "Stimulus,Descriptors\n1,woody;pine\n2,rose\n3,fruity;apple\n4,green\n"


@pytest.fixture
def warehouse(tmp_path: Path):
    with DuckDBWarehouse(tmp_path / "test.duckdb") as opened:
        opened.init()
        yield opened


@pytest.fixture
def one_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A registry with a single tiny file, and a function that lands a version of it."""
    spec = config.SourceFile(
        table="demo_behavior",
        path="demo.csv",
        required=("Stimulus", "Descriptors"),
        columns=("Stimulus", "Descriptors"),
        min_rows=2,
    )
    fake = config.Registry("http://unused", {"r1": "x"}, {"demo_behavior": spec})
    monkeypatch.setattr("fdp.load.registry", lambda: fake)
    monkeypatch.setattr("fdp.triage.registry", lambda: fake)
    monkeypatch.setenv("FDP_DATA_DIR", str(tmp_path))

    def land(release: str, content: str = HEALTHY) -> None:
        path = extract.landing_path(release, "demo_behavior")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    return land
