#!/usr/bin/env python3
"""Compare the yearly cost of health plans under different levels of care.

Usage:
    python3 plan_cost.py INPUT.json [--format markdown|json] [--spending-curve]
                         [--pretax-rate RATE]

INPUT.json describes the plans and the usage scenarios. The format is in
reference/calculator-input.md next to this script's folder. Use "-" to read the
input from standard input.

The script uses only the Python standard library. It simulates each claim in
order: copays, the deductible (embedded or not), coinsurance, each person's
out-of-pocket cap and the plan's out-of-pocket maximum. All money is handled as
exact decimals and rounded to cents per claim.

Exit codes: 0 success, 2 the input has a problem (the message says what).
"""

import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

# ---------------------------------------------------------------------------
# 2027 limits. Every number is from the source named beside it; see
# reference/2027-numbers.md for the links.
# ---------------------------------------------------------------------------
LIMITS_2027 = {
    # IRS Revenue Procedure 2026-24
    "hsa_limit": {"self": Decimal("4500"), "family": Decimal("9000")},
    "hsa_catch_up": Decimal("1000"),  # 26 U.S.C. 223(b)(3), age 55 or older
    "hdhp_min_deductible": {"self": Decimal("1750"), "family": Decimal("3500")},
    "hdhp_max_oop": {"self": Decimal("8700"), "family": Decimal("17400")},
    # CMS 2027 Premium Adjustment Percentage guidance (January 29, 2026)
    "aca_max_oop": {"self": Decimal("12000"), "family": Decimal("24000")},
    # IRS Revenue Procedure 2026-35, section 3.16
    "fsa_limit": Decimal("3500"),
}

CENT = Decimal("0.01")
ZERO = Decimal("0")
MAX_AMOUNT = Decimal("10000000")  # sanity bound for any single dollar figure
MAX_CLAIM_COUNT = 1000
MAX_PLANS = 8
MAX_SCENARIOS = 6
MAX_PEOPLE = 12

SPENDING_CURVE_LEVELS = [0, 500, 1000, 2500, 5000, 10000, 25000, 50000, 100000]

SCRIPT_VERSION = "1.0.0"


class InputError(Exception):
    """Raised when the input file has a problem the user must fix."""


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def to_money(value, where, allow_none=False):
    """Turn a JSON number (or numeric string) into a non-negative Decimal."""
    if value is None:
        if allow_none:
            return None
        raise InputError(f"{where} is missing.")
    if isinstance(value, bool):
        raise InputError(f"{where} must be a number, not true or false.")
    if isinstance(value, (int, float)):
        amount = Decimal(str(value))
    elif isinstance(value, str):
        cleaned = value.replace("$", "").replace(",", "").strip()
        try:
            amount = Decimal(cleaned)
        except Exception:
            raise InputError(f"{where} must be a number; got {value!r}.")
    else:
        raise InputError(f"{where} must be a number; got {value!r}.")
    if not amount.is_finite():
        raise InputError(f"{where} must be a finite number.")
    if amount < 0:
        raise InputError(f"{where} cannot be negative; got {value}.")
    if amount > MAX_AMOUNT:
        raise InputError(f"{where} looks too large ({value}). Check the number.")
    return amount


def to_rate(value, where):
    """Coinsurance or tax rate: accepts 0.2 or 20 (meaning 20%)."""
    amount = to_money(value, where)
    if amount > 1:
        if amount <= 100:
            amount = amount / Decimal("100")
        else:
            raise InputError(f"{where} must be a fraction like 0.2 or a percent like 20; got {value}.")
    return amount


def usd(value, whole=True):
    if value is None:
        return "n/a"
    q = value.quantize(Decimal("1") if whole else CENT, rounding=ROUND_HALF_UP)
    sign = "-" if q < 0 else ""
    q = abs(q)
    text = f"{q:,.0f}" if whole else f"{q:,.2f}"
    return f"{sign}${text}"


def pct(rate):
    q = (rate * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    text = f"{q:f}".rstrip("0").rstrip(".")
    return f"{text}%"


# ---------------------------------------------------------------------------
# Parsing the input
# ---------------------------------------------------------------------------
def parse_pair(value, where, coverage):
    """A deductible or out-of-pocket max: a number or {individual, family}.

    Returns (individual, family). For self-only coverage only the individual
    amount is used. For family coverage a bare number is the family amount.
    """
    if isinstance(value, dict):
        unknown = set(value) - {"individual", "family"}
        if unknown:
            raise InputError(f"{where} has unknown keys: {', '.join(sorted(unknown))}. Use individual and family.")
        ind = to_money(value.get("individual"), f"{where}.individual", allow_none=True)
        fam = to_money(value.get("family"), f"{where}.family", allow_none=True)
        if ind is None and fam is None:
            raise InputError(f"{where} needs an individual or family amount.")
        if coverage == "self" and ind is None:
            raise InputError(f"{where} needs an individual amount for self-only coverage.")
        if coverage == "family" and fam is None:
            raise InputError(f"{where} needs a family amount for family coverage.")
        if ind is not None and fam is not None and ind > fam:
            raise InputError(f"{where}: the individual amount ({ind}) is larger than the family amount ({fam}).")
        return ind, fam
    amount = to_money(value, where)
    if coverage == "self":
        return amount, None
    return None, amount


def parse_premium(value, where):
    if isinstance(value, (int, float, str)) and not isinstance(value, bool):
        return cents(to_money(value, f"{where} (yearly)"))
    if not isinstance(value, dict):
        raise InputError(f"{where} must be a number (yearly) or an object such as "
                         "{\"per_paycheck\": 85.5, \"paychecks_per_year\": 26}.")
    if "annual" in value:
        return cents(to_money(value["annual"], f"{where}.annual"))
    if "monthly" in value:
        return cents(to_money(value["monthly"], f"{where}.monthly") * 12)
    if "per_paycheck" in value:
        per = to_money(value["per_paycheck"], f"{where}.per_paycheck")
        n = value.get("paychecks_per_year")
        if isinstance(n, bool) or not isinstance(n, int) or n not in (12, 24, 26, 52, 13, 27, 53):
            raise InputError(f"{where}.paychecks_per_year must be a whole number such as 12, 24, 26 or 52.")
        return cents(per * n)
    raise InputError(f"{where} needs annual, monthly, or per_paycheck with paychecks_per_year.")


def parse_rule(value, where):
    """How one kind of service is charged.

    A bare number is a flat copay that applies before the deductible.
    """
    if isinstance(value, (int, float, str)) and not isinstance(value, bool):
        return {"kind": "copay", "copay": to_money(value, where), "after_deductible": False}
    if not isinstance(value, dict):
        raise InputError(f"{where} must be a copay amount or an object.")
    unknown = set(value) - {"copay", "coinsurance", "after_deductible", "free"}
    if unknown:
        raise InputError(f"{where} has unknown keys: {', '.join(sorted(unknown))}.")
    if value.get("free") is True:
        if len(value) > 1:
            raise InputError(f"{where}: free cannot be combined with other keys.")
        return {"kind": "free"}
    after = value.get("after_deductible")
    if after is not None and not isinstance(after, bool):
        raise InputError(f"{where}.after_deductible must be true or false.")
    if "copay" in value and "coinsurance" in value:
        raise InputError(f"{where}: use copay or coinsurance, not both.")
    if "copay" in value:
        return {"kind": "copay", "copay": to_money(value["copay"], f"{where}.copay"),
                "after_deductible": bool(after)}
    if "coinsurance" in value:
        return {"kind": "coinsurance", "coinsurance": to_rate(value["coinsurance"], f"{where}.coinsurance"),
                "after_deductible": True if after is None else after}
    raise InputError(f"{where} needs copay, coinsurance, or free.")


PLAN_KEYS = {
    "name", "premium", "deductible", "out_of_pocket_max", "embedded_deductible", "coinsurance",
    "services", "employer_hsa", "employer_hra", "hsa_eligible", "marketplace_metal",
    "grandfathered", "fsa_available", "notes",
}


def parse_plan(raw, index, coverage):
    where = f"plans[{index}]"
    if not isinstance(raw, dict):
        raise InputError(f"{where} must be an object.")
    unknown = set(raw) - PLAN_KEYS
    if unknown:
        raise InputError(f"{where} has unknown keys: {', '.join(sorted(unknown))}.")
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise InputError(f"{where}.name is missing.")
    name = name.strip()[:80]
    where = f"plan \"{name}\""
    plan = {"name": name}
    if "premium" not in raw:
        raise InputError(f"{where}: premium is missing (use 0 if the employer pays all of it).")
    plan["premium"] = parse_premium(raw["premium"], f"{where}.premium")
    plan["ded_ind"], plan["ded_fam"] = parse_pair(raw.get("deductible", 0), f"{where}.deductible", coverage)
    if "out_of_pocket_max" not in raw:
        raise InputError(f"{where}: out_of_pocket_max is missing. It is on the plan's Summary of Benefits and Coverage.")
    plan["oop_ind"], plan["oop_fam"] = parse_pair(raw["out_of_pocket_max"], f"{where}.out_of_pocket_max", coverage)
    plan["coinsurance"] = to_rate(raw.get("coinsurance", 0), f"{where}.coinsurance")
    embedded = raw.get("embedded_deductible")
    if embedded is not None and not isinstance(embedded, bool):
        raise InputError(f"{where}.embedded_deductible must be true or false.")
    if coverage == "family":
        if embedded is None:
            embedded = plan["ded_ind"] is not None
        if embedded and plan["ded_ind"] is None:
            raise InputError(f"{where}: embedded_deductible is true, so give deductible.individual too.")
    else:
        embedded = False
    plan["embedded"] = embedded
    services = raw.get("services", {})
    if not isinstance(services, dict):
        raise InputError(f"{where}.services must be an object that maps a service name to its cost sharing.")
    plan["services"] = {}
    for key, value in services.items():
        if not isinstance(key, str) or not key.strip():
            raise InputError(f"{where}.services has an empty service name.")
        plan["services"][key.strip().lower()] = parse_rule(value, f"{where}.services.{key}")
    if "preventive" not in plan["services"]:
        plan["services"]["preventive"] = {"kind": "free"}
    plan["employer_hsa"] = cents(to_money(raw.get("employer_hsa", 0), f"{where}.employer_hsa"))
    plan["employer_hra"] = cents(to_money(raw.get("employer_hra", 0), f"{where}.employer_hra"))
    if plan["employer_hsa"] > 0 and plan["employer_hra"] > 0:
        raise InputError(f"{where}: give employer_hsa or employer_hra, not both.")
    for flag in ("hsa_eligible", "grandfathered", "fsa_available"):
        value = raw.get(flag, False)
        if not isinstance(value, bool):
            raise InputError(f"{where}.{flag} must be true or false.")
        plan[flag] = value
    if plan["employer_hsa"] > 0 and not plan["hsa_eligible"]:
        raise InputError(f"{where}: employer_hsa is set, so set hsa_eligible to true (an HSA needs an HSA-eligible plan), "
                         "or use employer_hra if the money is an HRA.")
    metal = raw.get("marketplace_metal")
    if metal is not None:
        if not isinstance(metal, str) or metal.lower() not in {"catastrophic", "bronze", "silver", "gold", "platinum"}:
            raise InputError(f"{where}.marketplace_metal must be catastrophic, bronze, silver, gold or platinum.")
        metal = metal.lower()
    plan["marketplace_metal"] = metal
    if plan["ded_ind"] is not None and plan["oop_ind"] is not None and plan["ded_ind"] > plan["oop_ind"]:
        raise InputError(f"{where}: the individual deductible is larger than the individual out-of-pocket max.")
    if plan["ded_fam"] is not None and plan["oop_fam"] is not None and plan["ded_fam"] > plan["oop_fam"]:
        raise InputError(f"{where}: the family deductible is larger than the family out-of-pocket max.")
    return plan


def parse_claims(raw, where):
    if not isinstance(raw, list):
        raise InputError(f"{where} must be a list of claims.")
    claims = []
    for i, claim in enumerate(raw):
        cw = f"{where}[{i}]"
        if not isinstance(claim, dict):
            raise InputError(f"{cw} must be an object with service, cost and count.")
        unknown = set(claim) - {"service", "cost", "count", "note"}
        if unknown:
            raise InputError(f"{cw} has unknown keys: {', '.join(sorted(unknown))}.")
        service = claim.get("service", "other")
        if not isinstance(service, str) or not service.strip():
            raise InputError(f"{cw}.service must be a name such as primary_care or other.")
        count = claim.get("count", 1)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0 or count > MAX_CLAIM_COUNT:
            raise InputError(f"{cw}.count must be a whole number from 0 to {MAX_CLAIM_COUNT}.")
        cost = cents(to_money(claim.get("cost"), f"{cw}.cost"))
        claims.append({"service": service.strip().lower(), "cost": cost, "count": count})
    return claims


def parse_scenario(raw, index, coverage):
    where = f"scenarios[{index}]"
    if not isinstance(raw, dict):
        raise InputError(f"{where} must be an object.")
    unknown = set(raw) - {"name", "people", "claims", "notes"}
    if unknown:
        raise InputError(f"{where} has unknown keys: {', '.join(sorted(unknown))}.")
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise InputError(f"{where}.name is missing (for example Low, Expected, High).")
    name = name.strip()[:40]
    where = f"scenario \"{name}\""
    if "people" in raw and "claims" in raw:
        raise InputError(f"{where}: use people or claims, not both.")
    if "people" in raw:
        people_raw = raw["people"]
        if not isinstance(people_raw, list) or not people_raw:
            raise InputError(f"{where}.people must be a non-empty list.")
        if len(people_raw) > MAX_PEOPLE:
            raise InputError(f"{where}: at most {MAX_PEOPLE} people.")
        people = []
        for p, person in enumerate(people_raw):
            pw = f"{where}.people[{p}]"
            if not isinstance(person, dict):
                raise InputError(f"{pw} must be an object with name and claims.")
            unknown = set(person) - {"name", "claims"}
            if unknown:
                raise InputError(f"{pw} has unknown keys: {', '.join(sorted(unknown))}.")
            pname = person.get("name") or f"Person {p + 1}"
            if not isinstance(pname, str):
                raise InputError(f"{pw}.name must be text.")
            people.append({"name": pname.strip()[:40] or f"Person {p + 1}",
                           "claims": parse_claims(person.get("claims", []), f"{pw}.claims")})
    elif "claims" in raw:
        people = [{"name": "Person 1", "claims": parse_claims(raw["claims"], f"{where}.claims")}]
    else:
        raise InputError(f"{where} needs claims (one person) or people (each with claims). "
                         "Use an empty claims list for a year with no care.")
    if coverage == "self" and len(people) > 1:
        raise InputError(f"{where} lists {len(people)} people but coverage is self. Set coverage to family.")
    return {"name": name, "people": people}


def parse_input(data):
    if not isinstance(data, dict):
        raise InputError("The input must be a JSON object with coverage, plans and scenarios.")
    unknown = set(data) - {"year", "coverage", "age_55_or_older", "pretax_rate", "plans", "scenarios", "notes"}
    if unknown:
        raise InputError(f"Unknown top-level keys: {', '.join(sorted(unknown))}.")
    year = data.get("year", 2027)
    if year != 2027:
        raise InputError("This calculator's limits are verified for 2027 only. Set year to 2027 (or leave it out).")
    coverage = data.get("coverage")
    if coverage not in ("self", "family"):
        raise InputError("coverage must be \"self\" (one person) or \"family\" (anyone besides the employee is covered).")
    age55 = data.get("age_55_or_older", False)
    if not isinstance(age55, bool):
        raise InputError("age_55_or_older must be true or false.")
    pretax = data.get("pretax_rate")
    pretax = None if pretax is None else to_rate(pretax, "pretax_rate")
    if pretax is not None and pretax > Decimal("0.6"):
        raise InputError("pretax_rate looks too high. Use the combined marginal rate, for example 0.25 for 25%.")
    plans_raw = data.get("plans")
    if not isinstance(plans_raw, list) or not plans_raw:
        raise InputError("plans must be a non-empty list.")
    if len(plans_raw) > MAX_PLANS:
        raise InputError(f"Compare at most {MAX_PLANS} plans at a time.")
    plans = [parse_plan(p, i, coverage) for i, p in enumerate(plans_raw)]
    names = [p["name"].lower() for p in plans]
    if len(set(names)) != len(names):
        raise InputError("Each plan needs a different name.")
    scen_raw = data.get("scenarios", [])
    if not isinstance(scen_raw, list):
        raise InputError("scenarios must be a list.")
    if len(scen_raw) > MAX_SCENARIOS:
        raise InputError(f"Use at most {MAX_SCENARIOS} scenarios.")
    scenarios = [parse_scenario(s, i, coverage) for i, s in enumerate(scen_raw)]
    snames = [s["name"].lower() for s in scenarios]
    if len(set(snames)) != len(snames):
        raise InputError("Each scenario needs a different name.")
    if "worst case" in snames:
        raise InputError("\"Worst case\" is added automatically; give your scenario another name.")
    return {"coverage": coverage, "age55": age55, "pretax": pretax, "plans": plans, "scenarios": scenarios}


# ---------------------------------------------------------------------------
# The cost model
# ---------------------------------------------------------------------------
def caps_for(plan, coverage):
    """Return (deductible_individual, deductible_family, per_person_oop_cap, plan_oop_cap)."""
    if coverage == "self":
        return plan["ded_ind"], None, None, plan["oop_ind"]
    per_person = plan["oop_ind"]
    if not plan["grandfathered"]:
        aca = LIMITS_2027["aca_max_oop"]["self"]
        per_person = aca if per_person is None else min(per_person, aca)
    ded_ind = plan["ded_ind"] if plan["embedded"] else None
    return ded_ind, plan["ded_fam"], per_person, plan["oop_fam"]


def simulate(plan, people, coverage):
    """Return the out-of-pocket cost (before any HRA) and a per-person breakdown."""
    ded_ind, ded_fam, per_cap, plan_cap = caps_for(plan, coverage)
    plan_ded_met = ZERO
    plan_oop = ZERO
    breakdown = []
    for person in people:
        person_ded_met = ZERO
        person_oop = ZERO
        for claim in person["claims"]:
            rule = plan["services"].get(claim["service"])
            for _ in range(claim["count"]):
                cost = claim["cost"]
                pay = ZERO
                ded_part = ZERO
                if rule is not None and rule["kind"] == "free":
                    pay = ZERO
                elif rule is not None and rule["kind"] == "copay" and not rule["after_deductible"]:
                    pay = min(rule["copay"], cost)
                elif rule is not None and rule["kind"] == "coinsurance" and not rule["after_deductible"]:
                    pay = cents(cost * rule["coinsurance"])
                else:
                    # The deductible applies first.
                    if coverage == "self":
                        remaining = ded_ind - person_ded_met
                    elif ded_ind is not None:  # embedded family deductible
                        remaining = min(ded_ind - person_ded_met, ded_fam - plan_ded_met)
                    else:  # one deductible for the whole family
                        remaining = ded_fam - plan_ded_met
                    remaining = max(ZERO, remaining)
                    ded_part = min(cost, remaining)
                    rest = cost - ded_part
                    if rule is not None and rule["kind"] == "copay":
                        after = min(rule["copay"], rest)
                    else:
                        rate = rule["coinsurance"] if rule is not None else plan["coinsurance"]
                        after = cents(rest * rate)
                    pay = ded_part + after
                    person_ded_met += ded_part
                    plan_ded_met += ded_part
                # Out-of-pocket caps: this person's cap and the plan's cap.
                room = plan_cap - plan_oop
                if per_cap is not None:
                    room = min(room, per_cap - person_oop)
                pay = cents(max(ZERO, min(pay, room)))
                person_oop += pay
                plan_oop += pay
        breakdown.append({"name": person["name"], "out_of_pocket": person_oop})
    return plan_oop, breakdown


def totals_for(plan, oop_before_hra):
    hra_used = min(plan["employer_hra"], oop_before_hra)
    oop = oop_before_hra - hra_used
    total = plan["premium"] + oop - plan["employer_hsa"]
    return {"out_of_pocket": oop, "hra_used": hra_used, "total": total}


def worst_case_oop(plan, coverage):
    return plan["oop_ind"] if coverage == "self" else plan["oop_fam"]


def hsa_room(plan, coverage, age55):
    limit = LIMITS_2027["hsa_limit"][coverage] + (LIMITS_2027["hsa_catch_up"] if age55 else ZERO)
    return max(ZERO, limit - plan["employer_hsa"])


def checks_for(plan, coverage, age55):
    """Plain-language checks against the 2027 limits. Returns a list of strings."""
    notes = []
    tier = coverage
    aca = LIMITS_2027["aca_max_oop"]
    if not plan["grandfathered"]:
        top = worst_case_oop(plan, coverage)
        if top > aca[tier]:
            notes.append(f"Out-of-pocket max {usd(top)} is above the 2027 ACA limit of {usd(aca[tier])}. "
                         "Check the number; a plan above it is usually grandfathered or not ACA-compliant "
                         "(for example short-term coverage).")
        if coverage == "family" and plan["oop_ind"] is not None and plan["oop_ind"] > aca["self"]:
            notes.append(f"The individual out-of-pocket max {usd(plan['oop_ind'])} is above the 2027 self-only "
                         f"limit of {usd(aca['self'])}; the calculator caps each person at {usd(aca['self'])}.")
    if not plan["hsa_eligible"] and plan["marketplace_metal"] in ("bronze", "catastrophic"):
        notes.append(f"Marketplace {plan['marketplace_metal']} plans can be HSA-eligible starting in 2026 "
                     "(IRS Notice 2026-5) if the plan is available through a marketplace; set hsa_eligible "
                     "to true to see HSA room.")
    if plan["hsa_eligible"]:
        metal = plan["marketplace_metal"]
        if metal in ("bronze", "catastrophic"):
            notes.append(f"Marketplace {metal} plans count as HSA-eligible starting in 2026 even outside the usual "
                         "HDHP limits (IRS Notice 2026-5), if the plan is available through a marketplace.")
        else:
            min_ded = LIMITS_2027["hdhp_min_deductible"][tier]
            max_oop = LIMITS_2027["hdhp_max_oop"][tier]
            problems = []
            ded = plan["ded_ind"] if coverage == "self" else plan["ded_fam"]
            if ded < min_ded:
                problems.append(f"the deductible {usd(ded)} is below the 2027 HDHP minimum of {usd(min_ded)}")
            if coverage == "family" and plan["embedded"] and plan["ded_ind"] is not None and plan["ded_ind"] < min_ded:
                problems.append(f"each person's deductible {usd(plan['ded_ind'])} is below the 2027 family HDHP "
                                f"minimum of {usd(min_ded)} (IRS Publication 969)")
            top = worst_case_oop(plan, coverage)
            if top > max_oop:
                problems.append(f"the out-of-pocket max {usd(top)} is above the 2027 HDHP limit of {usd(max_oop)}")
            if problems:
                notes.append("Marked HSA-eligible, but " + "; ".join(problems)
                             + ". Check the plan's documents before counting on an HSA.")
            else:
                notes.append("Meets the 2027 HDHP deductible and out-of-pocket limits for an HSA.")
        room = hsa_room(plan, coverage, age55)
        extra = " (includes the $1,000 catch-up for age 55 or older)" if age55 else ""
        if plan["employer_hsa"] > 0:
            notes.append(f"HSA: you can add up to {usd(room)} of your own money in 2027{extra}, after the employer's "
                         f"{usd(plan['employer_hsa'])}.")
        else:
            notes.append(f"HSA: you can put in up to {usd(room)} in 2027{extra}.")
    return notes


def analyze(model, spending_curve=False, pretax_rate=None):
    coverage = model["coverage"]
    pretax = pretax_rate if pretax_rate is not None else model["pretax"]
    results = []
    for plan in model["plans"]:
        row = {
            "plan": plan["name"],
            "premium": plan["premium"],
            "employer_hsa": plan["employer_hsa"],
            "employer_hra": plan["employer_hra"],
            "scenarios": [],
            "checks": checks_for(plan, coverage, model["age55"]),
        }
        used = {c["service"] for s in model["scenarios"] for p in s["people"] for c in p["claims"]}
        unlisted = sorted(used - set(plan["services"]) - {"other"})
        if unlisted:
            row["checks"].append("Billed through the deductible, then coinsurance, because this plan entry does not "
                                 "list them under services: " + ", ".join(unlisted) + ".")
        for scen in model["scenarios"]:
            before, breakdown = simulate(plan, scen["people"], coverage)
            t = totals_for(plan, before)
            entry = {"name": scen["name"], "out_of_pocket_before_hra": before, **t, "people": breakdown}
            if pretax is not None:
                entry["tax_savings"] = tax_savings(plan, t["out_of_pocket"], coverage, model["age55"], pretax)
            row["scenarios"].append(entry)
        worst_before = worst_case_oop(plan, coverage)
        wt = totals_for(plan, worst_before)
        worst = {"name": "Worst case", "out_of_pocket_before_hra": worst_before, **wt, "people": []}
        if pretax is not None:
            worst["tax_savings"] = tax_savings(plan, wt["out_of_pocket"], coverage, model["age55"], pretax)
        row["worst_case"] = worst
        if spending_curve:
            curve = []
            for level in SPENDING_CURVE_LEVELS:
                people = [{"name": "Person 1", "claims": [{"service": "other", "cost": Decimal(level), "count": 1}]}]
                before, _ = simulate(plan, people, coverage)
                curve.append({"spending": Decimal(level), **totals_for(plan, before)})
            row["spending_curve"] = curve
        results.append(row)
    return {"coverage": coverage, "pretax_rate": pretax, "plans": results,
            "scenario_names": [s["name"] for s in model["scenarios"]]}


def tax_savings(plan, out_of_pocket, coverage, age55, rate):
    """Tax saved if this year's out-of-pocket costs are paid with pre-tax HSA or FSA money."""
    if plan["hsa_eligible"]:
        room = hsa_room(plan, coverage, age55)
    elif plan["fsa_available"]:
        room = LIMITS_2027["fsa_limit"]
    else:
        return None
    return cents(min(out_of_pocket, room) * rate)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def employer_money_text(row):
    if row["employer_hsa"] > 0:
        return f"{usd(row['employer_hsa'])} HSA"
    if row["employer_hra"] > 0:
        return f"{usd(row['employer_hra'])} HRA"
    return "none"


def to_markdown(result):
    names = result["scenario_names"] + ["Worst case"]
    lines = []
    tier = "self-only" if result["coverage"] == "self" else "family"
    lines.append(f"## Yearly cost by plan ({tier} coverage, 2027, in-network)")
    lines.append("")
    lines.append("| Plan | Your premiums | Employer money | " + " | ".join(names) + " |")
    lines.append("| --- | ---: | --- | " + " | ".join(["---:"] * len(names)) + " |")
    for row in result["plans"]:
        cells = [usd(s["total"]) for s in row["scenarios"]] + [usd(row["worst_case"]["total"])]
        lines.append(f"| {row['plan']} | {usd(row['premium'])} | {employer_money_text(row)} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("Each cost is your premiums plus your out-of-pocket costs, minus employer HSA money. "
                 "HRA money only pays costs, so it counts only up to what you spend. "
                 "Worst case means reaching the out-of-pocket maximum.")
    lines.append("")
    # Cheapest per scenario
    lines.append("### Lowest total in each scenario")
    lines.append("")
    for i, name in enumerate(names):
        def total_at(row, i=i):
            return row["scenarios"][i]["total"] if i < len(row["scenarios"]) else row["worst_case"]["total"]
        best = min(total_at(r) for r in result["plans"])
        winners = [r["plan"] for r in result["plans"] if total_at(r) == best]
        others = sorted(total_at(r) - best for r in result["plans"] if total_at(r) != best)
        gap = f" (next plan costs {usd(others[0])} more)" if others else ""
        lines.append(f"- {name}: {', '.join(winners)} at {usd(best)}{gap}")
    lines.append("")
    lines.append("### Your out-of-pocket costs")
    lines.append("")
    lines.append("| Plan | " + " | ".join(names) + " |")
    lines.append("| --- | " + " | ".join(["---:"] * len(names)) + " |")
    for row in result["plans"]:
        cells = []
        for s in row["scenarios"] + [row["worst_case"]]:
            text = usd(s["out_of_pocket"])
            if s["hra_used"] > 0:
                text += f" (after {usd(s['hra_used'])} HRA)"
            cells.append(text)
        lines.append(f"| {row['plan']} | " + " | ".join(cells) + " |")
    lines.append("")
    multi = any(len(s["people"]) > 1 for row in result["plans"] for s in row["scenarios"])
    if multi:
        lines.append("### Out-of-pocket by person")
        lines.append("")
        for row in result["plans"]:
            parts = []
            for s in row["scenarios"]:
                people = ", ".join(f"{p['name']} {usd(p['out_of_pocket'])}" for p in s["people"])
                parts.append(f"{s['name']}: {people}")
            lines.append(f"- {row['plan']}: " + "; ".join(parts))
        lines.append("")
    if result["pretax_rate"] is not None:
        rate = pct(result["pretax_rate"])
        lines.append(f"### Possible tax savings at a {rate} combined tax rate")
        lines.append("")
        lines.append("If you pay the out-of-pocket costs with pre-tax HSA or health FSA money. "
                     "Not included in the totals above.")
        lines.append("")
        lines.append("| Plan | " + " | ".join(names) + " |")
        lines.append("| --- | " + " | ".join(["---:"] * len(names)) + " |")
        for row in result["plans"]:
            vals = [s.get("tax_savings") for s in row["scenarios"] + [row["worst_case"]]]
            cells = ["no pre-tax account" if v is None else usd(v) for v in vals]
            lines.append(f"| {row['plan']} | " + " | ".join(cells) + " |")
        lines.append("")
    if any("spending_curve" in row for row in result["plans"]):
        lines.append("### Total yearly cost at different levels of medical spending")
        lines.append("")
        lines.append("One person's care billed through the deductible and coinsurance (copays ignored), "
                     "at the plan's allowed prices.")
        lines.append("")
        lines.append("| Medical spending | " + " | ".join(r["plan"] for r in result["plans"]) + " |")
        lines.append("| ---: | " + " | ".join(["---:"] * len(result["plans"])) + " |")
        for k, level in enumerate(SPENDING_CURVE_LEVELS):
            cells = [usd(r["spending_curve"][k]["total"]) for r in result["plans"]]
            lines.append(f"| {usd(Decimal(level))} | " + " | ".join(cells) + " |")
        lines.append("")
    lines.append("### Checks and notes")
    lines.append("")
    any_check = False
    for row in result["plans"]:
        for note in row["checks"]:
            lines.append(f"- {row['plan']}: {note}")
            any_check = True
    if not any_check:
        lines.append("- No problems found.")
    lines.append("")
    lines.append("### Assumptions")
    lines.append("")
    lines.append("- Costs are the plan's in-network allowed amounts that were entered; out-of-network care can cost more "
                 "and may not count toward these limits.")
    lines.append("- Preventive care is $0 unless the plan entry says otherwise. Services not listed use the deductible, "
                 "then the plan's coinsurance.")
    if result["coverage"] == "family":
        lines.append("- Family plans: each person's costs stop at the individual out-of-pocket max, and never above the "
                     "2027 self-only limit of $12,000 on non-grandfathered plans (U.S. Department of Labor ACA FAQs Part XXVII).")
    lines.append("- The plan's own documents decide what is covered. This is an estimate, not insurance or tax advice.")
    return "\n".join(lines) + "\n"


def to_jsonable(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_jsonable(v) for v in obj]
    return obj


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare the yearly cost of health plans (2027 limits).")
    parser.add_argument("input", help="JSON input file, or - for standard input")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--spending-curve", action="store_true",
                        help="also show total cost at several levels of medical spending")
    parser.add_argument("--pretax-rate", type=str, default=None,
                        help="combined marginal tax rate, such as 0.25, to estimate HSA or FSA tax savings")
    parser.add_argument("--version", action="version", version=f"plan_cost.py {SCRIPT_VERSION}")
    args = parser.parse_args(argv)
    try:
        if args.input == "-":
            text = sys.stdin.read()
        else:
            with open(args.input, encoding="utf-8") as handle:
                text = handle.read()
        try:
            data = json.loads(text, parse_float=str)
        except json.JSONDecodeError as err:
            raise InputError(f"The input is not valid JSON: {err.msg} at line {err.lineno}, column {err.colno}.")
        model = parse_input(data)
        rate = None
        if args.pretax_rate is not None:
            rate = to_rate(args.pretax_rate, "--pretax-rate")
            if rate > Decimal("0.6"):
                raise InputError("--pretax-rate looks too high. Use the combined marginal rate, for example 0.25.")
        if not model["scenarios"] and not args.spending_curve:
            raise InputError("Add at least one scenario (for example Low, Expected and High), or use --spending-curve.")
        result = analyze(model, spending_curve=args.spending_curve, pretax_rate=rate)
    except InputError as err:
        print(f"Input problem: {err}", file=sys.stderr)
        return 2
    except OSError as err:
        print(f"Could not read the input file: {err}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(to_jsonable(result), indent=2))
    else:
        sys.stdout.write(to_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
