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

At 2,000 users LightGBM ranks attempts better than either linear model and improves average log loss. Logistic regression has lower loss when each user counts equally. Neither result proves that one model is better for a new student.

**Important limitation.** Only 63 test attempts from 34 users fell in the 2,000-user tree model’s target band. Of these, 51 succeeded. This 81% outcome exceeds the predicted range. Low overall calibration error can hide trouble in sparse groups. Recall labels estimates experimental and fills empty slots with separate unscored suggestions.

The baseline uses the last published user rating. Problem position is a rough proxy for difficulty in the richer models. Two problems with the same letter receive the same estimate for a given user. Current problem ratings and tags help filter live options but were unavailable as verified historical inputs.

AUC measures ranking. Log loss penalizes confident mistakes. ECE is the count-weighted absolute difference between mean predicted and observed success in ten equal-width bins. The JSON bin rows give the lower percentage boundary, count, mean prediction and observed fraction. The extra equal-user loss gives each account equal weight.

## Evidence

- 2,000 users · [sample audit](codeforces-2000.md) · [metrics and calibration bins](metrics-2000.json)
- 5,000 users · [sample audit](codeforces-5000.md) · [metrics and calibration bins](metrics-5000.json)
