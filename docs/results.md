# Can Recall predict a seven-day solve?

We predict acceptance within seven days of a first visible solo submission. This measures people who actually submit. Anyone who only reads a problem is missing.

All runs use the same 59,509 validation and 39,510 test attempts from the first 2,000 sampled accounts. Training grows at each checkpoint. See the [sampling design](../NOTES.md#milestone-13--scaling-to-2000-users).

| Sample | Training examples | Model | AUC ↑ | Log loss ↓ | ECE ↓ | Equal-user loss ↓ | In 50–70% | Actual solve rate there |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| 2,000 | 268,066 | Rating only | 0.5577 | 0.2175 | 0.0071 | 0.3432 | 0 | — |
| 2,000 | 268,066 | Logistic regression | 0.6783 | 0.2109 | 0.0071 | 0.3259 | 210 | 83.3% |
| 2,000 | 268,066 | LightGBM | 0.6864 | 0.2070 | 0.0065 | 0.3335 | 63 | 81.0% |
| 5,000 | 675,424 | Rating only | 0.5577 | 0.2176 | 0.0071 | 0.3434 | 0 | — |
| 5,000 | 675,424 | Logistic regression | 0.6784 | 0.2108 | 0.0073 | 0.3270 | 207 | 84.1% |
| 5,000 | 675,424 | LightGBM | 0.6873 | 0.2067 | 0.0064 | 0.3345 | 54 | 77.8% |
| 10,000 | 1,367,180 | Rating only | 0.5577 | 0.2176 | 0.0071 | 0.3434 | 0 | — |
| 10,000 | 1,367,180 | Logistic regression | 0.6774 | 0.2109 | 0.0073 | 0.3275 | 220 | 85.5% |
| 10,000 | 1,367,180 | LightGBM | 0.6877 | 0.2066 | 0.0062 | 0.3336 | 44 | 75.0% |

Across all three sizes LightGBM ranks attempts better than either linear model and improves average log loss. Logistic regression has lower loss when each user counts equally. Neither result proves that one model is better for a new student.

Increasing the sample fivefold raised LightGBM AUC by 0.0013 and reduced log loss by about 0.0004. The observed differences are small. These runs use identical test rows, and statistical significance has not been established.

**Important limitation.** Only 44 test attempts from 25 users fell in the 10,000-user tree model’s target band. Of these, 33 succeeded. This 75% outcome exceeds the predicted range. Low overall calibration error can hide trouble in sparse groups. Recall labels estimates experimental and fills empty slots with separate unscored suggestions.

In a [secondary check](release-check.json) on 152,406 later attempts outside the original 2,000 accounts, the 10,000-user model reached 0.6852 AUC and 0.2043 log loss versus 0.6831 and 0.2047 for the 2,000-user version. Equal-user loss was slightly worse (0.30756 versus 0.30751). Of 189 in-band predictions, 131 succeeded (69.3%). These are new test attempts, but the larger model trained on earlier activity from this population. This comparison helped select the release and cannot stand in for a prospective student trial.

The baseline uses the last published user rating. Problem position is a rough proxy for difficulty in the richer models. Two problems with the same letter receive the same estimate for a given user. Current problem ratings and tags help filter live options but were unavailable as verified historical inputs.

AUC measures ranking. Log loss penalizes confident mistakes. ECE is the count-weighted absolute difference between mean predicted and observed success in ten equal-width bins. The JSON bin rows give the lower percentage boundary, count, mean prediction and observed fraction. The extra equal-user loss gives each account equal weight.

## Evidence

- 2,000 users · [sample audit](codeforces-2000.md) · [metrics and calibration bins](metrics-2000.json)
- 5,000 users · [sample audit](codeforces-5000.md) · [metrics and calibration bins](metrics-5000.json)
- 10,000 users · [sample audit](codeforces-10000.md) · [metrics and calibration bins](metrics-10000.json)
