"""CPU inference for numeric LightGBM trees. No training dependencies on Railway."""

import json
from functools import lru_cache
from math import exp
from pathlib import Path
from struct import pack, unpack


@lru_cache(maxsize=1)
def load():
    return json.loads(Path(__file__).with_name("model.json").read_text())


def predict(x, model):
    values = unpack(f"{len(x)}f", pack(f"{len(x)}f", *x))
    total = 0.0
    for tree in model["trees"]:
        node = tree
        while isinstance(node, list):
            feature, threshold, left, right = node
            node = left if values[feature] <= threshold else right
        total += node
    a, b = model["calibration"]
    return 1 / (1 + exp(-(a * total + b)))


def compact(node):
    if "leaf_value" in node:
        return node["leaf_value"]
    if node["decision_type"] != "<=":
        raise ValueError("Unsupported tree split")
    return [
        node["split_feature"],
        node["threshold"],
        compact(node["left_child"]),
        compact(node["right_child"]),
    ]
