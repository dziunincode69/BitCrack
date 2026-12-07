"""Measure the actual BitCrack device loop after initialization and warmup."""

import argparse
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("--seconds", type=float, default=3)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--configs", default="32,256,32;66,256,32;132,128,64;132,256,64;264,128,128")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = []
    configs = [tuple(map(int, config.split(","))) for config in args.configs.split(";")]
    for repeat in range(args.repeats):
        for blocks, threads, points in configs:
            result = subprocess.run(
                [str(args.executable.resolve()), str(blocks), str(threads), str(points), str(args.seconds)],
                text=True, capture_output=True, timeout=max(60, args.seconds + 30),
            )
            if result.returncode != 0:
                raise RuntimeError(result.stdout + result.stderr)
            record = json.loads(result.stdout.strip().splitlines()[-1])
            record["repeat"] = repeat + 1
            records.append(record)
            print(json.dumps(record), flush=True)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(records, indent=2) + "\n")


if __name__ == "__main__":
    main()
