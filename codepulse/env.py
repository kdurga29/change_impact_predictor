"""Load local server configuration without exposing secret values."""
from pathlib import Path
import os


def load_local_env() -> None:
    root = Path(__file__).resolve().parents[1]
    for path in (root / '.env.local', root / '.env'):
      if not path.is_file():
        continue
      for line in path.read_text(encoding='utf-8').splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        if stripped.startswith('export '):
            stripped = stripped[7:].lstrip()
        key, separator, value = stripped.partition('=')
        key = key.strip()
        if not separator or not key or not key.replace('_', 'A').isalnum() or key[0].isdigit():
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        os.environ.setdefault(key, value)
