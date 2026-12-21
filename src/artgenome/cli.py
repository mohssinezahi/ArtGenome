"""Run with python -m artgenome (all commands are local except ingest/run)."""

import argparse
import json
import logging
from pathlib import Path

from artgenome.eda import analyze
from artgenome.pipeline import ingest, validate
from artgenome.storage import load_config


def main() -> int:
    parser = argparse.ArgumentParser(description="ArtGenome Phase 1: ingestion and EDA")
    parser.add_argument("command", choices=["ingest", "validate", "eda", "run"])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="ArtGenome project directory")
    parser.add_argument("--config", type=Path, default=Path("configs/phase1.json"))
    parser.add_argument("--per-category", type=int, help="Override collection target (1 to 250)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    root = args.root.resolve()
    try:
        config_path = args.config if args.config.is_absolute() else root / args.config
        config = load_config(config_path)
        if args.per_category is not None:
            if not 1 <= args.per_category <= min(250, config["candidate_limit"]):
                parser.error("--per-category must be 1 to 250 and <= candidate_limit")
            config["per_category"] = args.per_category
        incomplete = False
        if args.command in ("ingest", "run"):
            result = ingest(root, config)
            print(json.dumps(result, indent=2))
            incomplete = result["status"] != "complete"
            if result["accepted_total"] == 0:
                return 2
        if args.command in ("validate", "run"):
            result = validate(root, config)
            print(json.dumps(result, indent=2))
            if not result["valid"]:
                return 1
        if args.command in ("eda", "run"):
            if args.command == "eda" and not validate(root, config)["valid"]:
                raise ValueError("Validation failed; inspect reports/validation.json")
            print(json.dumps(analyze(root), indent=2))
        return 2 if incomplete else 0
    except (OSError, ValueError, KeyError) as error:
        logging.error("%s", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
