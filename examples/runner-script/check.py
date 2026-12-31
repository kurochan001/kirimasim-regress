# Copyright (c) 2026 The kirimasim-regress Authors
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

"""A local runner for a queue with seven free slots."""

import argparse


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    size = 1 + (args.seed - 1) % 8
    free = 7
    if size > free:
        print(f"ERROR: burst of {size} exceeds {free} free slots")
        return 1
    print(f"PASS burst of {size} fits {free} free slots")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
