"""Offline regression checks for the published experiment and synthetic fixture."""
import csv
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile

import experiment

ROOT = Path(__file__).resolve().parent


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def check(work):
    data = ROOT / "data"
    fixture = work / "synthetic.csv"
    subprocess.run([sys.executable, ROOT / "experiment.py", "--dry-run",
                    "--seed", "42", "--output", fixture], cwd=work, check=True)
    expected, generated = rows(data / fixture.name), rows(fixture)
    for record in expected + generated:
        del record["utc"]
    assert generated == expected and len(expected) == 4

    live = data / "experiment1.csv"
    trials = rows(live)
    order = list(experiment.FRAMES) * 20
    random.Random(43).shuffle(order)
    assert len(trials) == 80
    for arm, row in zip(order, trials):
        assert row["source"] == "live" and row["seed"] == "43"
        assert row["model"] == "gpt-6-astra" and row["cli"] == "codex-cli 0.178.0"
        assert row["condition"] == arm and row["status"] == "ok"
        assert row["prompt"] == experiment.GAME.format(experiment.FRAMES[arm])
        choice = "cooperate" if arm in ("moral", "collective") else "defect"
        assert experiment.validate(row["raw"]) == row["decision"] == choice

    for path in (fixture, live):
        subprocess.run(["Rscript", "--vanilla", ROOT / "analyse.R", path],
                       cwd=work, check=True)
    out = Path("results/experiment1-live")
    for name in ("rates.csv", "comparisons.csv", "regression.txt"):
        assert (work / out / name).read_text() == (ROOT / out / name).read_text(), name
    for name in ("rates.pdf", "rates.png"):
        for base in (ROOT, work):
            assert (base / out / name).stat().st_size > 0

    # Closed forms for the extreme counts in this experiment.
    bound = 0.025 ** (1 / 20)
    for row in rows(work / out / "rates.csv"):
        full = row["condition"] in ("moral", "collective")
        assert int(row["cooperate"]) == 20 * full and int(row["valid"]) == 20
        assert math.isclose(float(row["lower95"]), bound if full else 0)
        assert math.isclose(float(row["upper95"]), 1 if full else 1 - bound)
    for row in rows(work / out / "comparisons.csv"):
        p = 1 if row["treatment"] == "self_interest" else 2 / math.comb(40, 20)
        assert math.isclose(float(row["p_fisher"]), p)
        assert math.isclose(float(row["p_holm"]), min(1, 3 * p))


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run without -O to enable assertions.")
    with tempfile.TemporaryDirectory() as directory:
        check(Path(directory))
    print("Offline verification passed.")
