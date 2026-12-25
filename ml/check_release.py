"""Secondary rolling test outside the fixed 2,000-account comparison."""

import json
from pathlib import Path

import numpy as np

from .collect import ROOT, read
from .features import stream
from .predict import predict
from .train import evaluate


def main():
    cohort = read(ROOT / "cohort-10000.gz")
    cohort["users"] = cohort["users"][2000:]
    models = {
        n: json.loads((ROOT / f"{n}-LightGBM.json").read_text()) for n in (2000, 10000)
    }
    predictions = {n: [] for n in models}
    users = []
    labels = []
    for part, user, x, y in stream(ROOT, cohort, 8000):
        if part != "test":
            continue
        users.append(user)
        labels.append(y)
        for n, model in models.items():
            predictions[n].append(predict(x, model))
    result = {"users": len(set(users)), "examples": len(labels), "models": {}}
    for n, p in predictions.items():
        metrics = evaluate(np.array(labels), np.array(p), np.array(users))
        result["models"][n] = metrics
        print(n, {k: v for k, v in metrics.items() if k != "bins"})
    Path("docs/release-check.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
