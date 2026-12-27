# Calculator input and method

`scripts/plan_cost.py` reads one JSON file. A complete example is in `examples/employer-ppo-vs-hdhp-family.json`.

## Top level

| Key | Required | Meaning |
| --- | --- | --- |
| `coverage` | yes | `"self"` (only the employee or enrollee) or `"family"` (anyone else is covered too) |
| `plans` | yes | 1 to 8 plans |
| `scenarios` | yes | 1 to 6 usage scenarios, usually Low, Expected and High. "Worst case" is added automatically |
| `year` | no | Only `2027` is accepted, because the limits are verified for 2027 |
| `age_55_or_older` | no | `true` adds the $1,000 HSA catch-up to the HSA room shown |
| `pretax_rate` | no | Combined marginal tax rate (0.22 or 22) for the optional tax savings table |
| `notes` | no | Free text, ignored |

## Each plan

Read these from the plan's Summary of Benefits and Coverage (SBC).

| Key | Required | Meaning |
| --- | --- | --- |
| `name` | yes | Short unique name, such as "PPO 750" |
| `premium` | yes | The person's share only: a yearly number, or `{"monthly": 180}`, or `{"per_paycheck": 85.50, "paychecks_per_year": 26}` |
| `deductible` | no (0) | A number, or `{"individual": 750, "family": 1500}` |
| `out_of_pocket_max` | yes | A number, or `{"individual": 4000, "family": 8000}` |
| `coinsurance` | no (0) | The person's share after the deductible: 0.2 or 20 both mean 20% |
| `embedded_deductible` | no | For family coverage. Defaults to true when both an individual and a family deductible are given, false when only a family amount is given |
| `services` | no | Cost sharing by service name (see below). Services not listed go through the deductible, then coinsurance |
| `employer_hsa` | no (0) | Yearly employer HSA money. Needs `hsa_eligible: true`. It is the person's to keep, so it is subtracted from the total even if unused |
| `employer_hra` | no (0) | Yearly employer HRA money. It only pays costs, so it is subtracted only up to the person's costs |
| `hsa_eligible` | no (false) | true for a high deductible plan that qualifies for an HSA |
| `marketplace_metal` | no | catastrophic, bronze, silver, gold or platinum, for marketplace plans |
| `fsa_available` | no (false) | true if a health FSA can be used with this plan (for the tax savings table) |
| `grandfathered` | no (false) | true only if the plan documents say it is grandfathered; turns off the ACA limit checks and the $12,000 cap per person |

### Service cost sharing

| Form | Meaning |
| --- | --- |
| `"primary_care": 30` | $30 copay, deductible does not apply |
| `"er": {"copay": 350, "after_deductible": true}` | Deductible first, then a $350 copay |
| `"specialty_drug": {"coinsurance": 0.4}` | Deductible first, then 40% instead of the plan's usual coinsurance |
| `"therapy": {"coinsurance": 0.2, "after_deductible": false}` | 20% from the first dollar, no deductible |
| `"preventive": {"free": true}` | $0. Preventive care is $0 by default; list it only to change that |

Use the same service names in the plans and in the claims, for example `primary_care`, `specialist`, `urgent_care`, `er`, `generic_drug`, `brand_drug`, `lab`, `imaging`, `surgery`, `other`. A claim whose service is not listed in a plan's `services` goes through the deductible and coinsurance, and the output names it so typos stand out.

## Each scenario

```json
{ "name": "Expected",
  "people": [
    { "name": "You", "claims": [ { "service": "primary_care", "cost": 160, "count": 3 } ] },
    { "name": "Child", "claims": [ { "service": "urgent_care", "cost": 220 } ] }
  ] }
```

- `cost` is the price of one service at the plan's allowed (negotiated) amount, not the list price. Good sources: the insurer's cost estimator tool or past Explanation of Benefits statements. When prices are unknown, use placeholders and say so in the answer.
- `count` defaults to 1. For drugs, use fills per year and the price per fill.
- For self-only coverage, `claims` can sit directly on the scenario instead of `people`.
- The same claims are run through every plan, so the comparison is like for like.

## Running it

```
python3 scripts/plan_cost.py input.json
python3 scripts/plan_cost.py input.json --spending-curve --pretax-rate 0.22
python3 scripts/plan_cost.py input.json --format json
```

Exit code 0 means success. Exit code 2 means the input has a problem; the message names the field to fix.

## How the math works (use this if Python is not available)

For each plan, go through the claims in order. For each claim:

1. Preventive care is $0. A service with a flat copay (deductible does not apply) costs the copay, or the price if that is lower; it does not count toward the deductible.
2. Otherwise the deductible applies first. The person pays the price until the deductible is met. Self-only: one deductible. Family with an embedded deductible: each person pays toward their own individual deductible until either theirs or the family deductible is met. Family without one: everyone's costs count toward one family deductible.
3. After the deductible, the person pays the plan's coinsurance share of the rest of the price (or the service's own coinsurance, or its copay if the copay applies after the deductible).
4. Out-of-pocket caps: stop charging a person once they reach the individual out-of-pocket max (and, on non-grandfathered family plans, never more than $12,000 for one person in 2027), and stop charging everyone once the family reaches the plan's out-of-pocket max.

Then for each scenario:

- Out-of-pocket = the sum from the steps above, minus any HRA money (HRA covers costs up to its amount).
- Total yearly cost = yearly premiums + out-of-pocket - employer HSA money.
- Worst case = yearly premiums + the out-of-pocket max (family max for family coverage) - HRA money up to that amount - employer HSA money.

Round each claim to the cent and show results in whole dollars. Show the arithmetic so the person can check it.
