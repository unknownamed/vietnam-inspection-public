"""Seal or dispatch the registered finite TRAIN446 existing-runner expansion."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group(required=True)
    commands.add_argument("--bind-gpu")
    commands.add_argument("--probe", action="store_true")
    commands.add_argument("--run", action="store_true")
    parser.add_argument("--freeze")
    parser.add_argument("--wait-for-resources", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from mnc_harness.surface7b_expansion446_dispatch_v2 import bind, current_gate, run
    from mnc_harness.reviewed_phase_handoff_v1 import pin
    if args.bind_gpu:
        result = bind(ROOT, args.bind_gpu)
    elif not args.freeze:
        raise ValueError("exact_frozen_source_binding_required")
    elif args.probe:
        result = current_gate(ROOT, pin(args.freeze))
    else:
        result = run(ROOT, pin(args.freeze), wait_for_resources=args.wait_for_resources)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
