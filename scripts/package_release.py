"""Create platform installers or downloadable archives from the PyInstaller output."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _find_inno_compiler() -> Path | None:
    on_path = shutil.which("iscc") or shutil.which("ISCC.exe")
    if on_path:
        return Path(on_path)
    candidates = [
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        / "Inno Setup 6"
        / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Inno Setup 6"
        / "ISCC.exe",
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "Programs"
        / "Inno Setup 6"
        / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _package_windows_installer(version: str, output_dir: Path) -> Path:
    iscc = _find_inno_compiler()
    if iscc is None:
        raise SystemExit(
            "Inno Setup 6 compiler (ISCC.exe) was not found. "
            "Install Inno Setup 6 to build the Windows .exe installer."
        )
    iss_path = Path("installer") / "bizledger.iss"
    if not iss_path.is_file():
        raise SystemExit(f"Installer script was not found: {iss_path}")

    clean_version = version.lstrip("v") or "1.0.0"
    output_base = f"BizLedger-Setup-{version}"
    cmd = [
        str(iscc),
        f"/DAppVersion={clean_version}",
        f"/DOutputDirPath={output_dir.resolve()}",
        f"/DOutputBaseName={output_base}",
        str(iss_path),
    ]
    print("Running:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    installer_path = output_dir / f"{output_base}.exe"
    if not installer_path.is_file():
        raise SystemExit(f"Expected installer was not created: {installer_path}")
    return installer_path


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

    if platform_name == "windows":
        installer = _package_windows_installer(version, output_dir)
        print(f"Created {installer}")
        return 0

    archive_base = output_dir / f"BizLedger-{platform_name}-{version}"
    if platform_name == "linux":
        archive = Path(shutil.make_archive(str(archive_base), "gztar", source.parent, source.name))
    else:
        archive = Path(shutil.make_archive(str(archive_base), "zip", source.parent, source.name))

    print(f"Created {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
