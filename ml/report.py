"""Generate the published comparison from measured JSON files."""

import json
from pathlib import Path

from .collect import STAGES


def main():
    print("""# Can Recall predict a seven-day solve?

We predict acceptance within seven days of a first visible solo submission. This measures people who actually submit. Anyone who only reads a problem is missing.

All runs use the same 59,509 validation and 39,510 test attempts from the first 2,000 sampled accounts. Training grows at each checkpoint. See the [sampling design](../NOTES.md#milestone-13--scaling-to-2000-users).

| Sample | Training examples | Model | AUC ↑ | Log loss ↓ | ECE ↓ | Equal-user loss ↓ | In 50–70% | Actual solve rate there |
|---|---:|---|---:|---:|---:|---:|---:|---:|""")
    links = []
    for n in STAGES[1:]:
        path = Path(f"docs/metrics-{n}.json")
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        if data["counts"][1:] != [59509, 39510]:
            raise ValueError("Different evaluation rows")
        for model, r in data["results"].items():
            rate = "—" if not r["target"] else f"{r['target_rate']:.1%}"
            print(
                f"| {n:,} | {data['counts'][0]:,} | {model} | {r['auc']:.4f} | {r['loss']:.4f} | {r['ece']:.4f} | {r['user_loss']:.4f} | {r['target']:,} | {rate} |"
            )
        links.append(
            f"- {n:,} users · [sample audit](codeforces-{n}.md) · [metrics and calibration bins]({path.name})"
        )
    print("""
At 2,000 users LightGBM ranks attempts better than either linear model and improves average log loss. Logistic regression has lower loss when each user counts equally. Neither result proves that one model is better for a new student.

**Important limitation.** Only 63 test attempts from 34 users fell in the 2,000-user tree model’s target band. Of these, 51 succeeded. This 81% outcome exceeds the predicted range. Low overall calibration error can hide trouble in sparse groups. Recall labels estimates experimental and fills empty slots with separate unscored suggestions.

The baseline uses the last published user rating. Problem position is a rough proxy for difficulty in the richer models. Two problems with the same letter receive the same estimate for a given user. Current problem ratings and tags help filter live options but were unavailable as verified historical inputs.

AUC measures ranking. Log loss penalizes confident mistakes. ECE is the count-weighted absolute difference between mean predicted and observed success in ten equal-width bins. The JSON bin rows give the lower percentage boundary, count, mean prediction and observed fraction. The extra equal-user loss gives each account equal weight.

## Evidence
""")
    print("\n".join(links))


if __name__ == "__main__":
    main()
