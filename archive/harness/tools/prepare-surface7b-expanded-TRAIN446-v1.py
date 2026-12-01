"""Materialize the already audited full eligible TRAIN pool; no ML/network."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print(json.dumps({"state": "inert_use_execute_for_metadata_preparation"}))
        return 0
    sys.path.insert(0, str(ROOT))
    from mnc_harness.surface7b_expansion446_v1 import prepare
    print(json.dumps(prepare(ROOT), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
