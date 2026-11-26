"""Module entrypoint for ``python -m agentledger``."""
from __future__ import annotations

from agentledger.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
