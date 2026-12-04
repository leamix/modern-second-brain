"""Фоновая синхронизация: brain sync каждые 15 минут.

macOS — агент launchd. Plist собирается здесь с путями этой установки, поэтому в репозитории нет файла
с чужими путями. Для другой ОС нужны те же enable / disable / enabled / status.
"""
from __future__ import annotations

import os
import plistlib
import subprocess
import time
from pathlib import Path
from typing import Optional

from . import config

LABEL = "local.brain.sync"
LAUNCHCTL = "/bin/launchctl"
AGENTS = Path.home() / "Library" / "LaunchAgents"
BOOTSTRAP_TRIES = 3
RETRY_DELAY = 1.0  # секунд между попытками; тесты ставят 0
LOG = Path.home() / "Library" / "Logs" / "brain-sync.log"


def plist_path(label: str = LABEL) -> Path:
    return Path(AGENTS) / f"{label}.plist"


def label_for_root(root: Path = None) -> str:
    """Use an existing agent only when its executable belongs to this checkout."""
    root = Path(root or config.ROOT).resolve()
    matches = []
    for path in Path(AGENTS).glob("*.plist"):
        try:
            data = plistlib.loads(path.read_bytes())
            args = data.get("ProgramArguments") or []
            label = data.get("Label")
            if args and isinstance(label, str) and label == path.stem and Path(args[0]).resolve() == root / "bin" / "brain":
                matches.append(label)
        except (OSError, ValueError, TypeError, plistlib.InvalidFileException):
            continue
    if len(matches) > 1:
        raise RuntimeError("Найдено несколько агентов этой установки: " + ", ".join(sorted(matches)))
    if matches:
        return matches[0]
    if plist_path().exists():
        raise RuntimeError("Метка local.brain.sync уже занята другой установкой")
    return LABEL


def render(root: Path = config.ROOT, log: Optional[Path] = None, label: str = LABEL) -> bytes:
    """По часам (:00, :15, :30, :45): StartInterval с ProcessType Background macOS откладывала на десятки
    минут. Если Mac спал, пропущенный запуск выполнится при пробуждении."""
    log = str(log or LOG)
    return plistlib.dumps({
        "Label": label,
        "ProgramArguments": [str(Path(root) / "bin" / "brain"), "sync"],
        "EnvironmentVariables": {"PYTHONUNBUFFERED": "1"},  # иначе журнал пуст до конца прогона
        "StartCalendarInterval": [{"Minute": minute} for minute in (0, 15, 30, 45)],
        "LowPriorityIO": True,
        "Nice": 10,
        "StandardOutPath": log,
        "StandardErrorPath": log,
    })


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run([LAUNCHCTL, *args], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"launchctl недоступен ({exc})") from None


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _unload(label: str) -> None:
    _launchctl("bootout", f"{_domain()}/{label}")  # не загружен — тоже нормально
    if plist_path(label).exists():
        plist_path(label).unlink()


def _log_text() -> str:
    home = str(Path.home())
    path = str(LOG)
    return "~" + path[len(home):] if path.startswith(home) else path


def enable(root: Path = config.ROOT) -> str:
    label = label_for_root(root)
    path = plist_path(label)
    path.parent.mkdir(parents=True, exist_ok=True)
    Path(LOG).parent.mkdir(parents=True, exist_ok=True)
    previous = path.read_bytes() if path.exists() else None
    _launchctl("bootout", f"{_domain()}/{label}")  # перезапуск с новым plist
    path.write_bytes(render(root, label=label))
    # bootstrap сразу после bootout иногда отвечает «Bootstrap failed: 5» — launchd ещё выгружает задачу.
    for attempt in range(BOOTSTRAP_TRIES):
        out = _launchctl("bootstrap", _domain(), str(path))
        if out.returncode == 0:
            break
        if attempt + 1 < BOOTSTRAP_TRIES:
            time.sleep(RETRY_DELAY)
    else:
        if previous is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(previous)
            _launchctl("bootstrap", _domain(), str(path))
        reason = out.stderr.strip() or f"код {out.returncode}"
        raise RuntimeError(f"{reason}; попробуй позже: brain autostart on")
    return f"синхронизация каждые 15 минут, журнал: {_log_text()}"


def disable() -> str:
    _unload(label_for_root())
    return "автозапуск выключен"


def enabled() -> bool:
    return _launchctl("print", f"{_domain()}/{label_for_root()}").returncode == 0


def status() -> str:
    if enabled():
        return f"автозапуск включён: каждые 15 минут, журнал: {_log_text()}"
    return "автозапуск выключен"
