"""Fit on early rows, calibrate on validation, score frozen test accounts."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from .audit import check_extension
from .collect import ROOT, STAGES, read
from .features import NAMES, stream
from .predict import compact, predict


def evaluate(y, p, users):
    bins = []
    ece = 0.0
    for i in range(10):
        mask = np.minimum((p * 10).astype(int), 9) == i
        if not mask.any():
            continue
        predicted, observed = p[mask].mean(), y[mask].mean()
        ece += abs(predicted - observed) * mask.mean()
        bins.append([i * 10, int(mask.sum()), float(predicted), float(observed)])
    focus = (p >= 0.5) & (p <= 0.7)
    return {
        "auc": float(roc_auc_score(y, p)),
        "loss": float(log_loss(y, p)),
        "ece": float(ece),
        "bins": bins,
        "target": int(focus.sum()),
        "target_users": len(set(users[focus])),
        "target_rate": float(y[focus].mean()) if focus.any() else None,
        "user_loss": float(log_loss(y, p, sample_weight=1 / np.bincount(users)[users])),
    }


def dataset(cohort, reference):
    dtype = np.dtype(
        [("part", "S10"), ("user", "i4"), ("x", "f4", (len(NAMES),)), ("y", "i1")]
    )
    data = np.fromiter(stream(ROOT, cohort, reference), dtype=dtype)
    return [data[data["part"] == s] for s in (b"train", b"validation", b"test")]


def fit(train, val, test):
    import lightgbm as lgb

    x, y = train["x"], train["y"]
    for name, width in [
        ("Rating only", 1),
        ("Logistic regression", len(NAMES)),
        ("LightGBM", len(NAMES)),
    ]:
        print("Fitting", name, flush=True)
        if name == "LightGBM":
            model = lgb.train(
                {
                    "objective": "binary",
                    "metric": "binary_logloss",
                    "num_threads": 4,
                    "learning_rate": 0.06,
                    "num_leaves": 15,
                    "min_data_in_leaf": 100,
                    "verbosity": -1,
                    "seed": 173,
                    "deterministic": True,
                    "force_col_wise": True,
                },
                lgb.Dataset(x, label=y, feature_name=list(NAMES)),
                num_boost_round=120,
            )

            def score(data, model=model):
                return model.predict(data["x"], raw_score=True, num_threads=4)

            artifact = {
                "trees": [t["tree_structure"] for t in model.dump_model()["tree_info"]]
            }
        else:
            scaler = StandardScaler().fit(x[:, :width])
            model = LogisticRegression(max_iter=500).fit(
                scaler.transform(x[:, :width]), y
            )
            weights = model.coef_[0] / scaler.scale_
            bias = float(model.intercept_[0] - weights @ scaler.mean_)

            def score(data, w=weights, b=bias):
                return data["x"][:, : len(w)] @ w + b

            artifact = {"weights": weights.tolist(), "bias": bias}
        calibrator = LogisticRegression(alpha=1e-5).fit(score(val)[:, None], val["y"])
        artifact["calibration"] = [
            float(calibrator.coef_[0, 0]),
            float(calibrator.intercept_[0]),
        ]
        p = calibrator.predict_proba(score(test)[:, None])[:, 1]
        if name == "LightGBM":
            artifact["trees"] = [compact(t) for t in artifact["trees"]]
            np.testing.assert_allclose(
                [predict(row, artifact) for row in test["x"][::37]], p[::37], atol=1e-9
            )
        result = evaluate(test["y"], p, test["user"])
        print(name, {k: v for k, v in result.items() if k != "bins"}, flush=True)
        yield name, result, artifact


def run(size):
    cohort = read(ROOT / f"cohort-{size}.gz")
    check_extension(cohort, read(ROOT / "cohort-2000.gz"), 2000)
    if len(cohort["users"]) != size:
        raise ValueError("Incomplete cohort")
    train, val, test = dataset(cohort, 2000)
    print(len(train), len(val), len(test), flush=True)
    report = {"size": size, "counts": [len(train), len(val), len(test)], "results": {}}
    for name, result, artifact in fit(train, val, test):
        report["results"][name] = result
        (ROOT / f"{size}-{name}.json").write_text(json.dumps(artifact))
    Path(f"docs/metrics-{size}.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--users", type=int, choices=STAGES[1:], required=True)
    with threadpool_limits(limits=4):
        run(parser.parse_args().users)
