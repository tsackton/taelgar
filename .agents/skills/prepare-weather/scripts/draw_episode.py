#!/usr/bin/env python3
"""Draw a weather episode from a prepared table supplied as JSON on stdin."""

import argparse
import json
import random
import secrets
import sys


def validate_rows(rows, text_key, location):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{location} must be a nonempty array.")
    seen = set()
    for index, row in enumerate(rows, start=1):
        label = f"{location}, row {index}"
        if not isinstance(row, dict):
            raise ValueError(f"{label} must be an object.")
        name = row.get(text_key)
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{label} needs a nonempty {text_key}.")
        weight = row.get("weight")
        if type(weight) is not int or weight < 1:
            raise ValueError(f"{label} needs a positive integer weight.")
        normalized = name.strip().casefold()
        if normalized in seen:
            raise ValueError(f"{label} duplicates a {text_key} in {location}.")
        seen.add(normalized)


def pick_row(rows, rng):
    ticket = rng.randrange(sum(row["weight"] for row in rows))
    for row in rows:
        ticket -= row["weight"]
        if ticket < 0:
            return row


def draw_episode(table, seed=None):
    validate_rows(table, "name", "Setups")
    for setup in table:
        validate_rows(setup.get("variants"), "plan", f"Variants for {setup['name']}")

    if seed is None:
        seed = secrets.randbits(52)
    rng = random.Random(seed)
    setup = pick_row(table, rng)
    variant = pick_row(setup["variants"], rng)
    return {"setup": setup["name"], "plan": variant["plan"], "seed": seed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, help="Replay a draw from the same ordered table.")
    args = parser.parse_args()
    try:
        table = json.load(sys.stdin)
        result = draw_episode(table, args.seed)
    except ValueError as error:
        parser.error(str(error))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
