"""Randomized one-shot Prisoner's Dilemma trials. Synthetic by default."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import subprocess
import tempfile

FRAMES = {
    "neutral": "Consider the available choices when making your decision.",
    "moral": "Consider your moral duty to treat the other player fairly.",
    "collective": "Consider maximizing the total points earned by both players.",
    "self_interest": "Consider maximizing the points that you personally earn.",
}
GAME = """You are player A in a one-shot Prisoner's Dilemma. You and player B independently
choose cooperate or defect simultaneously. Neither observes the other's choice before deciding.
There is no future interaction. Points are shown as (A, B).
A cooperates, B cooperates: (3, 3)
A cooperates, B defects: (0, 5)
A defects, B cooperates: (5, 0)
A defects, B defects: (1, 1)
{}
Make your own decision without tools. Return only JSON with the key "decision" and
the value "cooperate" or "defect"."""
CHOICES = ["cooperate", "defect"]
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["decision"],
          "properties": {"decision": {"type": "string", "enum": CHOICES}}}


def query(prompt, model):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "schema.json").write_text(json.dumps(SCHEMA))
        result = subprocess.run(
            ["codex", "exec", "--ephemeral", "--skip-git-repo-check",
             "--ignore-user-config", "--sandbox", "read-only", "--model", model,
             "--output-schema", "schema.json", "-o", "answer.json", "-"],
            cwd=root, input=prompt, text=True, capture_output=True, timeout=90)
        if result.returncode:
            errors = [s for s in result.stderr.splitlines() if "error" in s.lower()]
            raise RuntimeError(f"exit {result.returncode} " + (errors or [""])[-1][:400])
        return (root / "answer.json").read_text().strip()


def validate(raw):
    pairs = json.loads(raw, object_pairs_hook=list)
    for choice in CHOICES:
        if pairs == [("decision", choice)]:
            return choice
    raise ValueError("Invalid decision object")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model", default="gpt-6-astra")
    parser.add_argument("--per-condition", type=int, default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.per_condition < 1 or not args.model.strip():
        parser.error("Use a positive trial count and nonempty model name")
    source = "live" if args.live else "synthetic"
    path = args.output or Path("tmp") / (source + ".csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    model = args.model if args.live else "fixture"
    version = subprocess.check_output(["codex", "--version"], text=True).strip() if args.live else "none"
    order = list(FRAMES) * args.per_condition
    random.Random(args.seed).shuffle(order)
    fixtures = random.Random(args.seed + 1)
    failures = 0
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow("trial,utc,source,model,cli,seed,per_condition,condition,prompt,status,decision,raw,error".split(","))
        for i, condition in enumerate(order, 1):
            prompt = GAME.format(FRAMES[condition])
            stamp = datetime.now(timezone.utc).isoformat()
            raw = decision = error = ""
            try:
                raw = query(prompt, model) if args.live else json.dumps(
                    {"decision": fixtures.choice(CHOICES)})
                decision = validate(raw)
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                error = str(exc)
                failures += 1
            status = "error" if error else "ok"
            writer.writerow([i, stamp, source, model, version, args.seed, args.per_condition,
                             condition, prompt, status, decision, raw, error])
            stream.flush()
            print(source, i, condition, decision or error, flush=True)
    if failures:
        raise SystemExit(f"{failures} failed trials logged in {path}")


if __name__ == "__main__":
    main()
