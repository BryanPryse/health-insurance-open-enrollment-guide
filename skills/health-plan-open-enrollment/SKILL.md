---
name: health-plan-open-enrollment
description: Helps choose a health insurance plan at open enrollment or after a life event. Estimates each plan's total yearly cost (premiums plus out-of-pocket costs, minus employer HSA money) under low, expected and high use with a bundled calculator, checks HSA eligibility, and explains 2027 HSA, FSA, HDHP and out-of-pocket limits from IRS and CMS sources. Use when someone compares employer or marketplace (HealthCare.gov) health plans, asks whether a high deductible plan with an HSA is worth it, or asks about 2027 HSA or FSA limits.
---

# Health plan open enrollment

Help the person pick the health plan that fits their likely care and their budget. Do the arithmetic with the bundled calculator so every number can be checked. Never guess a premium, deductible, network status or drug coverage.

Files in this skill (paths are relative to this skill's folder):

- `reference/2027-numbers.md`: the only figures to quote, each with its official source.
- `reference/calculator-input.md`: the calculator's input format and the method to follow by hand if Python is not available.
- `scripts/plan_cost.py`: the calculator (Python 3, standard library only).
- `examples/employer-ppo-vs-hdhp-family.json`: a complete example input.

## Scope

- Covers employer plans (PPO, HMO, EPO, high deductible plans with an HSA), marketplace plans (HealthCare.gov and state marketplaces), HSA and FSA decisions, and 2027 limits.
- Medicare plan choices are out of scope: point to Medicare.gov or 1-800-MEDICARE. People enrolled in Medicare cannot put money in an HSA.
- This is an estimate, not insurance, tax or legal advice. Say so once, next to the recommendation.

## Step 1. Learn the situation

Ask only for what is missing, in one short message:

1. Employer plans, marketplace plans, or both (for example a spouse's employer)?
2. Who will be covered: just the person (self-only) or others too (family)? If an HSA is possible, is the account holder 55 or older?
3. The deadline. Employers set their own enrollment window, so ask for the date. For HealthCare.gov, open enrollment for 2027 coverage runs November 1, 2026 through January 15, 2027; state-run marketplaces set their own dates.
4. Outside open enrollment, changes usually need a qualifying life event. Marketplace: usually 60 days after the event (45 CFR 155.420). Employer plans generally must allow at least 30 days after marriage, birth, adoption or loss of other coverage (29 CFR 2590.701-6), and some allow longer.

## Step 2. Collect each plan's numbers

Ask for each plan's Summary of Benefits and Coverage (SBC). Employers' benefits sites and insurers usually post it; for a marketplace plan, look on the plan's details page or ask the insurer. If the person pastes or uploads it, read these from it:

- The person's premium per paycheck and paychecks per year (or per month).
- Deductible, individual and family. If the SBC lists both an individual and a family amount and says each family member must meet their own deductible, the deductible is embedded. If it lists one family amount, it is not.
- Out-of-pocket maximum, individual and family.
- Coinsurance after the deductible.
- Copays for primary care, specialists, urgent care, the emergency room and each drug tier, and whether each applies before or after the deductible.
- Employer HSA contribution or HRA amount, and whether the plan is HSA-eligible. For marketplace plans, the metal level.

Ask the person to check the insurer's provider directory for their doctors and the formulary for their drugs, and to call the doctor's office to confirm. Never say a provider or drug is covered; you cannot see network contracts.

## Step 3. Build the usage scenarios

Make Low, Expected and High scenarios for each person covered: visits by type, prescriptions (fills per year and price per fill), and planned care such as a surgery, a birth or therapy. Use the plan's allowed prices: the insurer's cost estimator tool or past Explanation of Benefits statements. If the person does not know prices, use clearly labeled placeholders and say the answer depends on them. The calculator adds the worst case (reaching the out-of-pocket maximum) on its own.

## Step 4. Run the calculator

Write the input as JSON (format in `reference/calculator-input.md`) and run:

```
python3 scripts/plan_cost.py plans.json --spending-curve
```

Add `--pretax-rate 0.22` (the person's combined marginal tax rate) to show possible HSA or FSA tax savings. Use `--format json` if you need the numbers for further work. If it exits with code 2, fix the field it names and run it again. Do not edit its results by hand.

If Python cannot run here, follow "How the math works" in `reference/calculator-input.md` and show the arithmetic.

## Step 5. Explain the result

1. Lead with a one-line answer: which plan costs the least at expected use, and which protects best in a bad year (worst case).
2. Show the calculator's main table, then 2 to 4 bullets on what drives the difference: the premium gap, the deductible, copays versus coinsurance, employer HSA or HRA money.
3. Use the spending curve to say roughly where the ranking flips (for example, "the PPO only comes out ahead if one person's medical bills pass about $X").
4. HSA-eligible plans: say how much more the person can put in (the calculator shows it). Mention that HSA money stays in the account from year to year and goes with them if they change jobs; that a general-purpose health FSA or HRA (check a spouse's too) generally blocks HSA contributions while a limited-purpose one does not; and that contributions stop once they enroll in Medicare.
5. Health FSAs: the 2027 limit and the use-it-or-lose-it rule, with the plan's carryover or grace period if it has one.
6. Marketplace plans: the enhanced premium tax credits have expired, so households above 400% of the federal poverty level no longer qualify for premium tax credits, and the caps on paying back excess credits are gone starting with tax year 2026; tell them to report income changes during the year. Marketplace bronze and catastrophic plans can now be HSA-eligible.
7. Repeat any warning from the calculator's "Checks and notes", in plain words.
8. End with next steps (check the network and drugs, enroll before the deadline) and the assumptions: the prices entered, in-network care, and that the plan's documents decide coverage.

## Facts to use

Quote only figures from `reference/2027-numbers.md`, and name the source next to each one. If the person asks about another year or a figure that is not in that file, say it is not in the verified list and point to the official source (IRS.gov, HealthCare.gov, CMS, or the plan's own documents) instead of guessing.

## Output format

- One-line answer.
- The cost table (and spending curve when it helps).
- What drives the difference.
- HSA, FSA or tax credit notes that apply.
- Deadline and next steps.
- Assumptions and the not-advice note.
