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
Across all three sizes LightGBM ranks attempts better than either linear model and improves average log loss. Logistic regression has lower loss when each user counts equally. Neither result proves that one model is better for a new student.

Increasing the sample fivefold raised LightGBM AUC by 0.0013 and reduced log loss by about 0.0004. The observed differences are small. These runs use identical test rows, and statistical significance has not been established.

**Important limitation.** Only 44 test attempts from 25 users fell in the 10,000-user tree model’s target band. Of these, 33 succeeded. This 75% outcome exceeds the predicted range. Low overall calibration error can hide trouble in sparse groups. Recall labels estimates experimental and fills empty slots with separate unscored suggestions.

In a [secondary check](release-check.json) on 152,406 later attempts outside the original 2,000 accounts, the 10,000-user model reached 0.6852 AUC and 0.2043 log loss versus 0.6831 and 0.2047 for the 2,000-user version. Equal-user loss was slightly worse (0.30756 versus 0.30751). Of 189 in-band predictions, 131 succeeded (69.3%). These are new test attempts, but the larger model trained on earlier activity from this population. This comparison helped select the release and cannot stand in for a prospective student trial.

The baseline uses the last published user rating. Problem position is a rough proxy for difficulty in the richer models. Two problems with the same letter receive the same estimate for a given user. Current problem ratings and tags help filter live options but were unavailable as verified historical inputs.

AUC measures ranking. Log loss penalizes confident mistakes. ECE is the count-weighted absolute difference between mean predicted and observed success in ten equal-width bins. The JSON bin rows give the lower percentage boundary, count, mean prediction and observed fraction. The extra equal-user loss gives each account equal weight.

## Evidence
""")
    print("\n".join(links))


if __name__ == "__main__":
    main()
