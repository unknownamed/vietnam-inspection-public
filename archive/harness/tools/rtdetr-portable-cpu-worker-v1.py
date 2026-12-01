"""Explicit optional entry to the portable CPU worker; no execution on import."""
from pathlib import Path
import sys

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from mnc_harness.adapters.rtdetr_portable_cpu_v1 import main
    raise SystemExit(main())
