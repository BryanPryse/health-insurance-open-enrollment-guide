"""Tests for skills/health-plan-open-enrollment/scripts/plan_cost.py.

Run from the plugin folder:  python3 -m unittest discover -s tests -v
Every expected number below was worked out by hand; the arithmetic is in the comments.
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "skills", "health-plan-open-enrollment")
SCRIPT = os.path.join(SKILL, "scripts", "plan_cost.py")
EXAMPLE = os.path.join(SKILL, "examples", "employer-ppo-vs-hdhp-family.json")

spec = importlib.util.spec_from_file_location("plan_cost", SCRIPT)
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)

D = Decimal


def run(data, **kwargs):
    model = pc.parse_input(json.loads(json.dumps(data), parse_float=str))
    return pc.analyze(model, **kwargs)


def plan_row(result, name):
    return next(r for r in result["plans"] if r["plan"] == name)


def scen(row, name):
    return next(s for s in row["scenarios"] if s["name"] == name)


def simple_self_plan(**over):
    plan = {"name": "A", "premium": 1200, "deductible": 1000, "coinsurance": 0.2, "out_of_pocket_max": 3000}
    plan.update(over)
    return plan


class SelfCoverage(unittest.TestCase):
    def test_deductible_then_coinsurance(self):
        # 1,000 deductible + 20% of 5,000 = 2,000 out of pocket; + 1,200 premium = 3,200.
        r = run({"coverage": "self", "plans": [simple_self_plan()],
                 "scenarios": [{"name": "Mid", "claims": [{"service": "other", "cost": 6000}]}]})
        s = scen(plan_row(r, "A"), "Mid")
        self.assertEqual(s["out_of_pocket"], D("2000.00"))
        self.assertEqual(s["total"], D("3200.00"))

    def test_out_of_pocket_cap(self):
        # 1,000 + 20% of 19,000 = 4,800, capped at the 3,000 maximum; + 1,200 = 4,200.
        r = run({"coverage": "self", "plans": [simple_self_plan()],
                 "scenarios": [{"name": "Big", "claims": [{"cost": 20000}]}]})
        s = scen(plan_row(r, "A"), "Big")
        self.assertEqual(s["out_of_pocket"], D("3000.00"))
        self.assertEqual(s["total"], D("4200.00"))
        self.assertEqual(plan_row(r, "A")["worst_case"]["total"], D("4200.00"))

    def test_copays_skip_deductible(self):
        # 4 visits x $25 copay = 100 (no deductible credit); a 500 lab bill all goes to the deductible = 500.
        plan = simple_self_plan(services={"primary_care": 25})
        r = run({"coverage": "self", "plans": [plan],
                 "scenarios": [{"name": "S", "claims": [{"service": "primary_care", "cost": 150, "count": 4},
                                                         {"service": "lab", "cost": 500}]}]})
        self.assertEqual(scen(plan_row(r, "A"), "S")["out_of_pocket"], D("600.00"))

    def test_copay_never_more_than_the_bill(self):
        plan = simple_self_plan(services={"generic_drug": 15})
        r = run({"coverage": "self", "plans": [plan],
                 "scenarios": [{"name": "S", "claims": [{"service": "generic_drug", "cost": 9, "count": 12}]}]})
        # 12 fills at $9 each: the copay is capped at the $9 price. 12 x 9 = 108.
        self.assertEqual(scen(plan_row(r, "A"), "S")["out_of_pocket"], D("108.00"))

    def test_copay_after_deductible(self):
        # ER bill 1,500 with $250 copay after the deductible: 1,000 deductible + min(250, 500) = 1,250.
        plan = simple_self_plan(services={"er": {"copay": 250, "after_deductible": True}})
        r = run({"coverage": "self", "plans": [plan],
                 "scenarios": [{"name": "S", "claims": [{"service": "er", "cost": 1500}]}]})
        self.assertEqual(scen(plan_row(r, "A"), "S")["out_of_pocket"], D("1250.00"))

    def test_service_coinsurance_override_and_no_deductible(self):
        # Specialty drug: 40% from the first dollar, no deductible: 0.4 x 2,000 = 800.
        # Then a 1,000 bill still meets the whole deductible: 1,000. Total 1,800.
        plan = simple_self_plan(out_of_pocket_max=9000,
                                services={"specialty_drug": {"coinsurance": 40, "after_deductible": False}})
        r = run({"coverage": "self", "plans": [plan],
                 "scenarios": [{"name": "S", "claims": [{"service": "specialty_drug", "cost": 2000},
                                                         {"service": "other", "cost": 1000}]}]})
        self.assertEqual(scen(plan_row(r, "A"), "S")["out_of_pocket"], D("1800.00"))

    def test_preventive_is_free_by_default(self):
        r = run({"coverage": "self", "plans": [simple_self_plan()],
                 "scenarios": [{"name": "S", "claims": [{"service": "preventive", "cost": 400}]}]})
        self.assertEqual(scen(plan_row(r, "A"), "S")["out_of_pocket"], D("0.00"))

    def test_premium_forms(self):
        for prem, expected in (({"per_paycheck": 85.5, "paychecks_per_year": 26}, D("2223.00")),
                               ({"monthly": 180}, D("2160.00")),
                               ({"annual": "1,234.56"}, D("1234.56")),
                               (999, D("999.00"))):
            r = run({"coverage": "self", "plans": [simple_self_plan(premium=prem)],
                     "scenarios": [{"name": "S", "claims": []}]})
            self.assertEqual(plan_row(r, "A")["premium"], expected)

    def test_hra_pays_costs_but_is_not_kept(self):
        # Out of pocket 2,000 (see first test); HRA pays 1,500 -> 500 left. Total 1,200 + 500 = 1,700.
        # Low use with no bills: the HRA is not money you keep, so the total is just the premium.
        # Worst case: 3,000 - 1,500 = 1,500 + 1,200 = 2,700.
        r = run({"coverage": "self", "plans": [simple_self_plan(employer_hra=1500)],
                 "scenarios": [{"name": "Mid", "claims": [{"cost": 6000}]}, {"name": "None", "claims": []}]})
        row = plan_row(r, "A")
        self.assertEqual(scen(row, "Mid")["out_of_pocket"], D("500.00"))
        self.assertEqual(scen(row, "Mid")["total"], D("1700.00"))
        self.assertEqual(scen(row, "None")["total"], D("1200.00"))
        self.assertEqual(row["worst_case"]["total"], D("2700.00"))

    def test_employer_hsa_is_subtracted_even_when_unused(self):
        plan = {"name": "H", "premium": 600, "deductible": 2000, "out_of_pocket_max": 5000,
                "coinsurance": 0.1, "employer_hsa": 750, "hsa_eligible": True}
        r = run({"coverage": "self", "plans": [plan], "scenarios": [{"name": "None", "claims": []}]})
        row = plan_row(r, "H")
        self.assertEqual(scen(row, "None")["total"], D("-150.00"))  # 600 - 750
        self.assertEqual(row["worst_case"]["total"], D("4850.00"))  # 600 + 5,000 - 750


class FamilyCoverage(unittest.TestCase):
    def test_aggregate_family_deductible(self):
        # One 3,500 family deductible. A: 3,000 (all deductible). B: 1,000 -> 500 deductible + 10% of 500 = 550.
        plan = {"name": "F", "premium": 0, "deductible": {"family": 3500}, "out_of_pocket_max": {"family": 7000},
                "coinsurance": 0.1}
        r = run({"coverage": "family", "plans": [plan],
                 "scenarios": [{"name": "S", "people": [{"name": "A", "claims": [{"cost": 3000}]},
                                                         {"name": "B", "claims": [{"cost": 1000}]}]}]})
        s = scen(plan_row(r, "F"), "S")
        self.assertEqual(s["out_of_pocket"], D("3550.00"))
        self.assertEqual([p["out_of_pocket"] for p in s["people"]], [D("3000.00"), D("550.00")])

    def test_embedded_deductible(self):
        # Individual 1,000 / family 2,000, 20% coinsurance, OOP 3,000 / 6,000.
        # A 5,000: 1,000 + 20% x 4,000 = 1,800.  B 500: all deductible = 500.
        # C 2,000: only 500 of family deductible left -> 500 + 20% x 1,500 = 800.  Total 3,100.
        plan = {"name": "E", "premium": 0, "deductible": {"individual": 1000, "family": 2000},
                "out_of_pocket_max": {"individual": 3000, "family": 6000}, "coinsurance": 0.2}
        people = [{"name": "A", "claims": [{"cost": 5000}]}, {"name": "B", "claims": [{"cost": 500}]},
                  {"name": "C", "claims": [{"cost": 2000}]}]
        r = run({"coverage": "family", "plans": [plan], "scenarios": [{"name": "S", "people": people}]})
        s = scen(plan_row(r, "E"), "S")
        self.assertEqual(s["out_of_pocket"], D("3100.00"))
        self.assertEqual([p["out_of_pocket"] for p in s["people"]], [D("1800.00"), D("500.00"), D("800.00")])

    def test_embedded_total_does_not_depend_on_order(self):
        plan = {"name": "E", "premium": 0, "deductible": {"individual": 1000, "family": 2000},
                "out_of_pocket_max": {"individual": 3000, "family": 6000}, "coinsurance": 0.2}
        people = [{"name": "C", "claims": [{"cost": 2000}]}, {"name": "B", "claims": [{"cost": 500}]},
                  {"name": "A", "claims": [{"cost": 5000}]}]
        r = run({"coverage": "family", "plans": [plan], "scenarios": [{"name": "S", "people": people}]})
        self.assertEqual(scen(plan_row(r, "E"), "S")["out_of_pocket"], D("3100.00"))

    def test_individual_out_of_pocket_cap_in_family(self):
        # A 20,000: 1,000 + 20% x 19,000 = 4,800 -> capped at individual 3,000.
        # B 20,000: family deductible has 1,000 left -> 1,000 + 3,800 = 4,800 -> capped at 3,000. Total 6,000.
        plan = {"name": "E", "premium": 0, "deductible": {"individual": 1000, "family": 2000},
                "out_of_pocket_max": {"individual": 3000, "family": 6000}, "coinsurance": 0.2}
        people = [{"name": "A", "claims": [{"cost": 20000}]}, {"name": "B", "claims": [{"cost": 20000}]},
                  {"name": "C", "claims": [{"cost": 100}]}]
        r = run({"coverage": "family", "plans": [plan], "scenarios": [{"name": "S", "people": people}]})
        s = scen(plan_row(r, "E"), "S")
        # C pays nothing: the 6,000 family maximum is already reached.
        self.assertEqual([p["out_of_pocket"] for p in s["people"]], [D("3000.00"), D("3000.00"), D("0.00")])
        self.assertEqual(s["out_of_pocket"], D("6000.00"))

    def test_aca_self_only_cap_applies_to_each_person(self):
        # Family deductible 5,000 (one number), 50% coinsurance, family max 20,000.
        # One person, 50,000 bill: 5,000 + 50% x 45,000 = 27,500 -> capped at the 2027 self-only limit 12,000.
        plan = {"name": "G", "premium": 0, "deductible": 5000, "out_of_pocket_max": 20000, "coinsurance": 0.5}
        data = {"coverage": "family", "plans": [plan],
                "scenarios": [{"name": "S", "people": [{"name": "A", "claims": [{"cost": 50000}]}]}]}
        self.assertEqual(scen(plan_row(run(data), "G"), "S")["out_of_pocket"], D("12000.00"))
        plan["grandfathered"] = True  # the ACA cap does not apply to grandfathered plans
        self.assertEqual(scen(plan_row(run(data), "G"), "S")["out_of_pocket"], D("20000.00"))


class Checks(unittest.TestCase):
    def checks(self, coverage, plan, **top):
        data = {"coverage": coverage, "plans": [plan], "scenarios": [{"name": "S", "claims": []}]}
        data.update(top)
        return " | ".join(plan_row(run(data), plan["name"])["checks"])

    def test_hdhp_deductible_too_low(self):
        text = self.checks("self", {"name": "H", "premium": 0, "deductible": 1500, "out_of_pocket_max": 5000,
                                    "hsa_eligible": True})
        self.assertIn("below the 2027 HDHP minimum of $1,750", text)

    def test_family_embedded_individual_deductible_too_low(self):
        text = self.checks("family", {"name": "H", "premium": 0,
                                      "deductible": {"individual": 2000, "family": 4000},
                                      "out_of_pocket_max": {"individual": 5000, "family": 10000},
                                      "hsa_eligible": True})
        self.assertIn("each person's deductible $2,000 is below the 2027 family HDHP minimum of $3,500", text)

    def test_hdhp_ok_and_room(self):
        text = self.checks("family", {"name": "H", "premium": 0, "deductible": {"family": 3600},
                                      "out_of_pocket_max": {"individual": 3500, "family": 7000},
                                      "hsa_eligible": True, "employer_hsa": 1000}, age_55_or_older=True)
        self.assertIn("Meets the 2027 HDHP deductible and out-of-pocket limits", text)
        # 9,000 family limit + 1,000 catch-up - 1,000 employer = 9,000.
        self.assertIn("you can add up to $9,000 of your own money", text)

    def test_hdhp_oop_too_high(self):
        text = self.checks("self", {"name": "H", "premium": 0, "deductible": 2000, "out_of_pocket_max": 9000,
                                    "hsa_eligible": True})
        self.assertIn("above the 2027 HDHP limit of $8,700", text)

    def test_marketplace_bronze_exception(self):
        text = self.checks("self", {"name": "B", "premium": 0, "deductible": 7500, "out_of_pocket_max": 10600,
                                    "hsa_eligible": True, "marketplace_metal": "bronze"})
        self.assertIn("IRS Notice 2026-5", text)
        self.assertNotIn("above the 2027 HDHP limit", text)
        self.assertNotIn("below the 2027 HDHP minimum", text)

    def test_aca_limit_warning(self):
        text = self.checks("self", {"name": "X", "premium": 0, "deductible": 2000, "out_of_pocket_max": 15000})
        self.assertIn("above the 2027 ACA limit of $12,000", text)

    def test_unlisted_services_are_named(self):
        data = {"coverage": "self", "plans": [simple_self_plan(services={"primary_care": 25})],
                "scenarios": [{"name": "S", "claims": [{"service": "primary care", "cost": 150},
                                                        {"service": "other", "cost": 10}]}]}
        text = " | ".join(plan_row(run(data), "A")["checks"])
        self.assertIn("primary care", text)  # the typo is shown, so it can be fixed


class TaxSavings(unittest.TestCase):
    def test_hsa_and_fsa_savings(self):
        hsa = {"name": "H", "premium": 0, "deductible": 2000, "out_of_pocket_max": 5000, "hsa_eligible": True,
               "employer_hsa": 4000}
        fsa = {"name": "P", "premium": 0, "deductible": 500, "out_of_pocket_max": 4000, "fsa_available": True}
        none = {"name": "N", "premium": 0, "deductible": 500, "out_of_pocket_max": 4000}
        r = run({"coverage": "self", "plans": [hsa, fsa, none],
                 "scenarios": [{"name": "S", "claims": [{"cost": 2000}]}]}, pretax_rate=D("0.25"))
        # HSA: out of pocket 2,000 but only 500 of room (4,500 - 4,000 employer) -> 25% x 500 = 125.
        self.assertEqual(scen(plan_row(r, "H"), "S")["tax_savings"], D("125.00"))
        # FSA: out of pocket 500 + 0 coinsurance = 500 -> 25% x 500 = 125.
        self.assertEqual(scen(plan_row(r, "P"), "S")["tax_savings"], D("125.00"))
        self.assertIsNone(scen(plan_row(r, "N"), "S")["tax_savings"])


class InputErrors(unittest.TestCase):
    def bad(self, data, fragment):
        with self.assertRaises(pc.InputError) as ctx:
            pc.parse_input(json.loads(json.dumps(data), parse_float=str))
        self.assertIn(fragment, str(ctx.exception))

    def test_messages(self):
        base = {"coverage": "self", "plans": [simple_self_plan()], "scenarios": [{"name": "S", "claims": []}]}
        self.bad({**base, "coverage": "couple"}, "coverage must be")
        self.bad({**base, "year": 2026}, "verified for 2027 only")
        self.bad({**base, "plans": [simple_self_plan(deductible=-5)]}, "cannot be negative")
        self.bad({**base, "plans": [simple_self_plan(deductible=5000)]}, "larger than the individual out-of-pocket max")
        self.bad({**base, "plans": [simple_self_plan(coinsurance=250)]}, "fraction like 0.2")
        self.bad({**base, "plans": [simple_self_plan(employer_hsa=500)]}, "set hsa_eligible to true")
        self.bad({**base, "plans": [simple_self_plan(), simple_self_plan()]}, "different name")
        self.bad({**base, "scenarios": [{"name": "S", "people": [{"claims": []}, {"claims": []}]}]},
                 "Set coverage to family")
        self.bad({**base, "scenarios": [{"name": "S", "claims": [{"cost": 10, "count": 1.5}]}]}, "whole number")
        self.bad({**base, "plans": [{"name": "Z", "premium": 1, "deductible": 0}]}, "out_of_pocket_max is missing")
        self.bad({**base, "plans": [simple_self_plan(colour="blue")]}, "unknown keys: colour")


class CommandLine(unittest.TestCase):
    def cli(self, *args, stdin=None):
        proc = subprocess.run([sys.executable, SCRIPT, *args], input=stdin, capture_output=True, text=True)
        return proc.returncode, proc.stdout, proc.stderr

    def test_example_markdown(self):
        code, out, err = self.cli(EXAMPLE, "--spending-curve", "--pretax-rate", "0.22")
        self.assertEqual(code, 0, err)
        self.assertIn("## Yearly cost by plan (family coverage, 2027, in-network)", out)
        self.assertIn("| PPO 750 |", out)
        self.assertIn("| HDHP 4000 with HSA |", out)
        self.assertIn("Worst case", out)
        self.assertIn("Meets the 2027 HDHP deductible and out-of-pocket limits", out)

    def test_example_json(self):
        code, out, err = self.cli(EXAMPLE, "--format", "json")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(len(data["plans"]), 2)

    def test_bad_json_exit_code(self):
        code, out, err = self.cli("-", stdin="{not json")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_missing_file_exit_code(self):
        code, out, err = self.cli(os.path.join(HERE, "no-such-file.json"))
        self.assertEqual(code, 2)
        self.assertIn("Could not read", err)


if __name__ == "__main__":
    unittest.main()
