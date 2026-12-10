"""Create a downloadable archive from the PyInstaller output."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: package_release.py <windows|macos|linux> <version>")

    platform_name, version = sys.argv[1:]
    if platform_name not in {"windows", "macos", "linux"}:
        raise SystemExit(f"Unsupported platform: {platform_name}")

    dist = Path("dist")
    mac_bundle = dist / "BizLedger.app"
    source = mac_bundle if platform_name == "macos" and mac_bundle.exists() else dist / "BizLedger"
    if not source.exists():
        raise SystemExit(f"PyInstaller output was not found: {source}")

    output_dir = Path("release")
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_base = output_dir / f"BizLedger-{platform_name}-{version}"

    if platform_name == "linux":
        archive = Path(shutil.make_archive(str(archive_base), "gztar", source.parent, source.name))
    else:
        archive = Path(shutil.make_archive(str(archive_base), "zip", source.parent, source.name))

    print(f"Created {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
