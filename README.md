# Health Insurance & HSA Plan Comparison

A Claude plugin that helps people choose a health insurance plan during open enrollment or after a life event such as marriage, a new baby or losing other coverage.

## What it does

- Compares up to eight plans side by side: the person's premiums plus their out-of-pocket costs, minus employer HSA money, under low, expected and high use, plus the worst case (hitting the out-of-pocket maximum).
- Handles copays, deductibles (including embedded family deductibles), coinsurance, each person's out-of-pocket cap, and employer HSA or HRA money.
- Shows where the cheapest plan changes as medical spending rises, and the possible tax savings from paying costs with HSA or FSA money.
- Checks plans against the 2027 limits: HSA contribution limits, high deductible health plan (HDHP) rules, health FSA limits and the ACA out-of-pocket maximum.
- Explains deadlines for employer plans and HealthCare.gov, and the 2027 marketplace changes.

Every 2027 figure the plugin quotes is in `skills/health-plan-open-enrollment/reference/2027-numbers.md`, with a link to the IRS, CMS, Department of Labor or regulation it came from.

## How to use it

Ask Claude something like:

- "Help me pick between my employer's PPO and the HSA plan for my family."
- "Is the high deductible plan worth it if I see a specialist every month?"
- "What are the 2027 HSA and FSA limits?"

Claude asks for each plan's Summary of Benefits and Coverage, builds low, expected and high scenarios with you, runs the bundled calculator, and explains the result.

## What is inside

| Path | Purpose |
| --- | --- |
| `skills/health-plan-open-enrollment/SKILL.md` | The workflow Claude follows |
| `skills/health-plan-open-enrollment/scripts/plan_cost.py` | The cost calculator (Python 3 standard library, no network access) |
| `skills/health-plan-open-enrollment/reference/2027-numbers.md` | Verified 2027 limits with sources |
| `skills/health-plan-open-enrollment/reference/calculator-input.md` | Calculator input format and the method, step by step |
| `skills/health-plan-open-enrollment/examples/` | A complete example input |
| `tests/test_plan_cost.py` | Tests with hand-checked answers |

Run the calculator yourself:

```
python3 skills/health-plan-open-enrollment/scripts/plan_cost.py skills/health-plan-open-enrollment/examples/employer-ppo-vs-hdhp-family.json --spending-curve
```

Run the tests: `python3 -m unittest discover -s tests -v`

## Privacy

The plugin has no server and sends nothing anywhere. The calculator runs inside the person's Claude session on the numbers they provide.

## Limits

- Estimates only, using the prices entered for in-network care. The plan's own documents decide what is covered. This is not insurance, tax or legal advice.
- The limits are for 2027. Other years are refused rather than guessed.
- It does not look up live plan data, provider networks or drug lists, and it does not enroll anyone. Medicare plan choices are out of scope.

## Disclaimer

This plugin gives general information and estimates only. It is not insurance, tax, legal, medical or financial advice, and using it creates no professional relationship. Your employer, insurer and plan documents (such as the Summary of Benefits and Coverage) decide what a plan covers and costs, and the IRS sets HSA and FSA rules. Check with your employer's benefits team, a licensed insurance agent or a tax professional before you choose a plan. The plugin and its results are provided "as is", without warranties of any kind, and Octo Props is not liable for decisions made using them, to the fullest extent permitted by law.

Use of this plugin is covered by the Octo Props [Terms of Use](https://octo-props.com/terms), [Disclaimer](https://octo-props.com/disclaimer) and [Privacy Policy](https://octo-props.com/privacy). Octo Props is not affiliated with or endorsed by Anthropic, any insurer, employer or government agency. Claude is a trademark of Anthropic, PBC.

## Support

Questions, wrong numbers or feature requests: email support@octo-props.com. Published by Octo Props (https://octo-props.com).

## License

MIT. See `LICENSE`.
