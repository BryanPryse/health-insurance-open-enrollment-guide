# How to calculate each plan's yearly cost

Follow these steps in order for every plan and every scenario. Run the same care through every plan so the comparison is like for like. If a code or calculation tool is available, use it for the arithmetic; otherwise write out each step. Check the method against the worked example at the end before showing results.

## What to gather for each plan

| Item | Notes |
| --- | --- |
| Yearly premium | The person's share only. Per paycheck times paychecks per year, or monthly times 12 |
| Deductible | Individual and family. Embedded means each family member has their own individual deductible |
| Out-of-pocket maximum | Individual and family |
| Coinsurance | The person's share after the deductible |
| Copays | For each service, and whether each applies before or after the deductible |
| Employer HSA money | Only with an HSA-eligible plan. It is the person's to keep, so subtract all of it |
| Employer HRA money | It only pays costs, so subtract it only up to the person's costs |

If a plan lists both an individual and a family deductible, treat it as embedded unless the plan documents say otherwise. If it lists only a family deductible, everyone's costs count toward that one amount.

## Step 1. Go through the care one item at a time

Take the people in order, and each person's care in order. Count repeat visits and refills separately, because the deductible or a cap can be reached partway through. Keep four running totals: each person's deductible paid, the family's deductible paid, each person's out-of-pocket, and the family's out-of-pocket.

For each item:

1. In-network preventive care is $0.
2. If the service has a flat copay and the deductible does not apply, the person pays the copay, or the price if that is lower. This does not count toward the deductible.
3. If the service has coinsurance and the deductible does not apply, the person pays that share of the price. This does not count toward the deductible.
4. Otherwise the deductible comes first. The person pays the price until the deductible is met:
   - Self-only: one deductible.
   - Family, embedded: until that person's individual deductible or the family deductible is met, whichever comes first.
   - Family, not embedded: until the one family deductible is met.
5. After the deductible, the person pays the coinsurance share of what is left of that price. Use the service's own coinsurance if it has one. If the service has a copay that applies after the deductible, use the copay or the amount left, whichever is lower.
6. Apply the caps. One person pays nothing more after reaching the individual out-of-pocket maximum. On family plans that are not grandfathered, no one person pays more than $12,000 in 2027, even if the plan lists only a family maximum. Everyone stops paying once the family out-of-pocket maximum is reached.

Round each item to the cent. A service the plan does not list goes through the deductible, then the plan's coinsurance; tell the person which ones were handled that way.

## Step 2. Add up each scenario

- HRA used = the employer HRA money or the out-of-pocket total, whichever is lower.
- Out-of-pocket = the total from Step 1 minus HRA used.
- Total yearly cost = yearly premium + out-of-pocket - employer HSA money.
- Worst case = yearly premium + the out-of-pocket maximum (family maximum for family coverage) - HRA money up to that amount - employer HSA money.

Show whole dollars in the final table.

## Step 3. Spending curve (optional)

To show where the ranking flips, work out each plan's total for one person's care at $0, $500, $1,000, $2,500, $5,000, $10,000, $25,000, $50,000 and $100,000 of allowed charges. Send all of it through the deductible and coinsurance, ignore copays, and say so.

## Step 4. Tax savings (optional)

Only if the person gives their combined marginal tax rate. Possible savings = the tax rate times the out-of-pocket costs they could pay with pre-tax money. Limit that amount to the HSA room left after the employer's contribution, or to the 2027 health FSA limit if the plan is not HSA-eligible and an FSA is available. Call it an estimate, and keep it out of the main totals.

## Step 5. Check each plan against the 2027 limits

Use the figures in `2027-numbers.md`.

- The out-of-pocket maximum should not be above the ACA limit unless the plan is grandfathered. If it is, ask the person to recheck the number.
- An HSA-eligible plan should meet the HDHP minimum deductible and maximum out-of-pocket for its coverage level. In a family plan with embedded deductibles, each person's deductible must also be at least the family HDHP minimum. If a check fails, tell the person to confirm HSA eligibility in the plan documents.
- Bronze and catastrophic plans available through a marketplace count as HSA-eligible starting in 2026, even outside the usual HDHP limits.
- HSA room = the 2027 HSA limit for the coverage level, plus $1,000 if the account holder is 55 or older, minus the employer's HSA contribution.

## Worked example

Plan numbers and prices are made up to show the method. Family coverage: You, Spouse and Child.

| | PPO | HDHP with HSA |
| --- | --- | --- |
| Premium | $210 x 26 = $5,460 | $95 x 26 = $2,470 |
| Deductible | $750 each, $1,500 family (embedded) | $4,000 family (not embedded) |
| Out-of-pocket maximum | $4,000 each, $8,000 family | $6,000 each, $8,000 family |
| Coinsurance | 20% | 20% |
| Copays, no deductible | Primary $30, specialist $60, urgent care $75, ER $350, generic $10, brand $45 | None |
| Employer HSA money | None | $1,000 |

Expected care:

- You: 3 primary visits at $160, 2 specialist visits at $280, 12 generic fills at $12. Total price $1,184.
- Spouse: 2 primary visits at $160, 12 brand fills at $310. Total price $4,040.
- Child: 3 primary visits at $140, 1 urgent care visit at $220. Total price $640.

PPO, expected:

- You: 3 x $30 + 2 x $60 + 12 x $10 = $330.
- Spouse: 2 x $30 + 12 x $45 = $600.
- Child: 3 x $30 + $75 = $165.
- Out-of-pocket $1,095. Total $5,460 + $1,095 = **$6,555**.

HDHP, expected:

- You: $1,184, all toward the $4,000 family deductible. $2,816 of it is left.
- Spouse: $2,816 finishes the deductible, then 20% of the other $1,224 is $244.80. Total $3,060.80.
- Child: 20% of $640 is $128.
- Out-of-pocket $4,372.80. Total $2,470 + $4,372.80 - $1,000 = $5,842.80, shown as **$5,843**.

High care is the same, plus an ER visit at $2,400 and a surgery at $28,000 for Spouse:

- PPO: Spouse has paid $600 in copays, then the $350 ER copay, for $950. The surgery would cost $750 + 20% of $27,250 = $6,200, but only $3,050 is left before the $4,000 individual maximum. Family out-of-pocket is $330 + $4,000 + $165 = $4,495. Total **$9,955**.
- HDHP: Spouse reaches the $6,000 individual maximum. Family out-of-pocket is $1,184 + $6,000 + $128 = $7,312. Total $2,470 + $7,312 - $1,000 = **$8,782**.

Worst case: PPO $5,460 + $8,000 = **$13,460**. HDHP $2,470 + $8,000 - $1,000 = **$9,470**.

| Plan | Expected | High | Worst case |
| --- | ---: | ---: | ---: |
| PPO | $6,555 | $9,955 | $13,460 |
| HDHP with HSA | $5,843 | $8,782 | $9,470 |

In this example the HDHP costs less in every scenario. The person would still need enough savings to pay the $4,000 deductible early in the year.
