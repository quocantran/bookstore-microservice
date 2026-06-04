#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path


def _load_env_file(env_path: Path):
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, val = line.partition('=')
        key = key.strip()
        val = val.strip()
        if key and key not in os.environ:
            os.environ[key] = val


def _bootstrap_env():
    """
    Load workspace-level env files when running manage.py directly from this service.
    This keeps DB credentials consistent with run_all.py behavior.
    """
    service_dir = Path(__file__).resolve().parent
    repo_root = service_dir.parent
    _load_env_file(repo_root / '.env')
    _load_env_file(repo_root / '.env.docker')


def main():
    """Run administrative tasks."""
    _bootstrap_env()
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'recommender_service.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
