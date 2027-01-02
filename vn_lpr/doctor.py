"""Dependency checks must still work if a binary wheel is missing."""

import os
import platform
import shutil
import sys
from importlib import metadata


def diagnose(folder):
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    result = dict(
        system=platform.system(),
        machine=platform.machine(),
        python=platform.python_version(),
        logical_cpus=os.cpu_count(),
        max_workers=2,
        disk_free_mib=shutil.disk_usage(folder).free >> 20,
        dependencies={},
    )
    issues = []
    if sys.version_info[:2] not in [(3, 11), (3, 12)] or platform.system() not in (
        "Windows",
        "Linux",
    ):
        issues.append("use Python 3.11 or 3.12 on Windows or Linux")
    for name, pin in [
        ("numpy", "2.2.6"),
        ("Pillow", "13.1.0"),
        ("opencv-python-headless", "5.1.0.95"),
    ]:
        try:
            current = metadata.version(name)
        except metadata.PackageNotFoundError:
            current = None
        result["dependencies"][name] = dict(installed=current, expected=pin)
        if current != pin:
            issues.append(f"install {name} from locks/release.txt")
    try:
        from .safety import available_memory
        from .study import runtime
        from .packs import PACK_SHA

        result.update(
            available_mib=available_memory() >> 20,
            resources=runtime(),
            catalog_sha256=PACK_SHA,
        )
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        issues.append(
            f"runtime unavailable ({type(exc).__name__}), check wheel and local filesystem"
        )
    result.update(issues=issues, compatible=not issues)
    return result
