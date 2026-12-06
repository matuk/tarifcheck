import hashlib
from pathlib import Path

import pytest
from synthetic_workbook import TECHNICAL_VERSION, build_workbook

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def workbook_path(tmp_path: Path) -> Path:
    return build_workbook(tmp_path / "synthetic.xlsx")


@pytest.fixture
def data_dir(tmp_path: Path, workbook_path: Path) -> Path:
    """A data directory whose registry points at the synthetic workbook, with its real hash."""
    directory = tmp_path / "tariff"
    directory.mkdir()
    write_registry(directory, {"test": (workbook_path, TECHNICAL_VERSION)})
    return directory


def write_registry(
    directory: Path,
    entries: dict[str, tuple[Path, str]],
    flat_rates: tuple[Path, str] | None = None,
) -> None:
    """Registry for synthetic files. ``flat_rates`` is attached to every tariff version."""
    blocks = []
    for version, (path, technical_version) in entries.items():
        sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        blocks.append(
            f'[sources."{version}"]\n'
            f'file = "{path.name}"\n'
            f'technical_version = "{technical_version}"\n'
            f'url = "https://example.invalid/{path.name}"\n'
            f'sha256 = "{sha256}"\n' + ('flat_rates = "test"\n' if flat_rates else "")
        )
    if flat_rates:
        path, printed_version = flat_rates
        blocks.append(
            '[flat_rates."test"]\n'
            f'file = "{path.name}"\n'
            f'printed_version = "{printed_version}"\n'
            f'url = "https://example.invalid/{path.name}"\n'
            f'sha256 = "{hashlib.sha256(path.read_bytes()).hexdigest()}"\n'
        )
    (directory / "sources.toml").write_text("\n".join(blocks), encoding="utf-8")
