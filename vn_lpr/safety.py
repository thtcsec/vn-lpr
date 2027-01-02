"""Local, bounded input and no-replace publication. Parents must be private."""

import ctypes
import json
import math
import os
import shutil
import stat
import sys
import warnings
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from PIL import Image

MIB = 1024**2
MAX_COUNT = 256
MAX_PREVIEW = 64
MAX_ROWS = 2048
MAX_IMAGE = 8 * MIB
MAX_MANIFEST = 6 * MIB
MAX_TEXT = MIB


def check_path(path):
    path = Path(path)
    if os.name == "nt" and (
        str(path).startswith(("\\\\", "//"))
        or any(
            ":" in part
            or part.endswith((" ", "."))
            and part != ".."
            or PureWindowsPath(part).is_reserved()
            for part in path.parts
            if part != path.anchor
        )
    ):
        raise ValueError("use an ordinary local path")
    current = Path(path.anchor or ".")
    for part in path.parts:
        if part == path.anchor:
            continue
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            continue
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("links and reparse points are not supported")
    return path


def relative(root, name):
    if (
        not isinstance(name, str)
        or not name
        or len(name) > 1024
        or name.count("/") > 32
        or "\\" in name
        or ":" in name
        or any(
            part in ("", ".", "..")
            or PureWindowsPath(part).is_reserved()
            or part.endswith((" ", "."))
            for part in name.split("/")
        )
    ):
        raise ValueError("expected ordinary relative file")
    return check_path(root / name)


def read(path, limit=MAX_TEXT):
    path = check_path(path)
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
        raise ValueError(f"expected regular input of at most {limit} bytes")
    flags = (
        os.O_RDONLY
        | getattr(os, "O_BINARY", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    with os.fdopen(os.open(path, flags), "rb") as f:
        # Windows Python 3.12 can expose different ctime semantics through
        # lstat and fstat. Compare each clock against the same API.
        def stamp(info):
            return info.st_size, info.st_mtime_ns, info.st_ctime_ns

        opened = os.fstat(f.fileno())
        if not os.path.samestat(before, opened) or stamp(before)[:2] != stamp(opened)[:2]:
            raise ValueError("file changed while opening")
        raw = f.read(before.st_size + 1)
        after = os.fstat(f.fileno())
        final = check_path(path).lstat()
        if stamp(opened) != stamp(after) or stamp(before) != stamp(final):
            raise ValueError("input changed during read")
        if len(raw) != before.st_size or not os.path.samestat(before, final):
            raise ValueError("input changed while reading")
        return raw


def parse(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(pairs) != len(obj):
            raise ValueError("duplicate JSON key")
        return obj

    def finite(s):
        n = float(s)
        if not math.isfinite(n):
            raise ValueError("non-finite number")
        return n

    # Limit container amplification before json.loads allocates objects.
    if raw.count(b"{") + raw.count(b"[") + raw.count(b",") > 350000:
        raise ValueError("too many JSON elements")
    try:
        result = json.loads(
            raw.decode("utf-8-sig"),
            object_pairs_hook=unique,
            parse_constant=finite,
            parse_float=finite,
        )

        def depth(obj, level=0):
            if level > 48:
                raise ValueError("JSON nesting too deep")
            if isinstance(obj, (dict, list)):
                for item in obj.values() if isinstance(obj, dict) else obj:
                    depth(item, level + 1)

        depth(result)
        return result
    except RecursionError as e:
        raise ValueError("JSON nesting too deep") from e


def load(path, limit=MAX_TEXT):
    return parse(read(path, limit))


def rows(value):
    if (
        not isinstance(value, list)
        or len(value) > MAX_ROWS
        or not all(isinstance(r, dict) for r in value)
    ):
        raise ValueError(f"expected at most {MAX_ROWS} records")
    return value


def decode(path, *, shape=None, raw=None):
    fmt = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}.get(path.suffix.lower())
    if not fmt:
        raise ValueError("use PNG or JPEG")
    if raw is None:
        raw = read(path, MAX_IMAGE)
    if len(raw) > MAX_IMAGE:
        raise ValueError("oversized image")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw), formats=[fmt]) as im:
                if (
                    im.format != fmt
                    or max(im.size) > 4096
                    or im.width * im.height > 4_000_000
                    or getattr(im, "is_animated", False)
                    or (shape and im.size != shape)
                ):
                    raise ValueError("unsupported image format, dimensions or frames")
                im.load()
                return im.copy()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        SyntaxError,
        OSError,
        OverflowError,
    ) as e:
        raise ValueError("invalid or oversized PNG/JPEG") from e


def bounded(n, maximum=MAX_COUNT):
    if type(n) is not int or not 1 <= n <= maximum:
        raise ValueError(f"choose a count between 1 and {maximum}")
    return n


def estimate(n, preview=False, *, workers=1):
    if type(workers) is not int or workers not in (1, 2):
        raise ValueError("choose one or two workers")
    bounded(n, MAX_PREVIEW if preview else MAX_COUNT)
    return dict(
        images=n,
        workers=workers,
        native_threads=1,
        extra_worker_mib=256 * (workers - 1),
        disk_mib=8 + n * (2 if preview else 1),
        memory_budget_mib=256 + 2 * n if preview else 256 + n // 2,
    )


def available_memory():
    if os.name == "nt":
        values = (ctypes.c_ulonglong * 8)()
        values[0] = ctypes.sizeof(values)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(values)):
            raise OSError("cannot query available memory")
        return values[2]
    if sys.platform.startswith("linux"):
        with open("/proc/meminfo", encoding="ascii") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    raise OSError("memory preflight requires Windows or Linux")


def preflight(dest, plan):
    dest = check_path(dest)
    if dest.exists():
        raise FileExistsError(f"choose a fresh output folder: {dest}")
    root = dest.parent
    while not root.exists():
        root = root.parent
    if shutil.disk_usage(root).free < (plan["disk_mib"] + 128) * MIB:
        raise OSError("insufficient disk space, free space or request fewer samples")
    if (
        plan["memory_budget_mib"] > 384
        or available_memory()
        < (plan["memory_budget_mib"] + 128 + plan["extra_worker_mib"]) * MIB
    ):
        raise ValueError("reduce the workload to fit the memory budget")
    return plan


def publish(src, dest):
    check_path(dest)
    if os.name == "nt":
        src.rename(dest)  # Windows fails if the destination exists.
        return
    if src.is_file():
        os.link(src, dest)
        return
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, "renameat2"):
        raise OSError("atomic no-replace rename unavailable on this platform")
    if libc.renameat2(-100, os.fsencode(src), -100, os.fsencode(dest), 1):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(dest))


@contextmanager
def staged(dest, plan, *, file=False):
    preflight(dest, plan)
    dest.parent.mkdir(parents=True, exist_ok=True)
    check_path(dest.parent)
    parent = dest.parent.stat()
    with TemporaryDirectory(dir=dest.parent) as temp:
        stage = Path(temp) / "payload"
        if not file:
            stage.mkdir()
        yield stage
        if not os.path.samestat(parent, check_path(dest.parent).stat()):
            raise ValueError("output parent changed")
        check_path(stage)
        publish(stage, dest)
