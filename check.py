"""Compare exported replay outcomes against a frozen, fictional fixture manifest."""
import argparse
import json
import sys


def identifier(value, field):
    if type(value) is not str or not value or value != value.strip():
        raise ValueError(f"{field} must be a nonblank string without outer whitespace")
    return value


def rows(raw, name, value_key, allowed):
    if type(raw) is not list or (name == "manifest" and not raw):
        raise ValueError(f"{name} must be a list" + (" with at least one case" if name == "manifest" else ""))
    by_id = {}
    for row in raw:
        if type(row) is not dict or set(row) != {"id", "revision", value_key}:
            raise ValueError(f"{name} rows must have exactly id, revision, {value_key}")
        case = identifier(row["id"], f"{name}.id")
        revision = identifier(row["revision"], f"{name}.revision")
        value = row[value_key]
        if type(value) is not str or value not in allowed:
            raise ValueError(f"{name}.{case}: invalid {value_key}")
        if case in by_id:
            raise ValueError(f"{name}: duplicate case {case}")
        by_id[case] = (revision, value)
    return by_id


def compare(data):
    if type(data) is not dict or set(data) != {"manifest", "baseline", "candidate"}:
        raise ValueError("input must contain exactly manifest, baseline and candidate")
    manifest = rows(data["manifest"], "manifest", "intent", {"must_keep", "must_fix"})
    baseline = rows(data["baseline"], "baseline", "result", {"PASS", "FAIL"})
    candidate = rows(data["candidate"], "candidate", "result", {"PASS", "FAIL"})
    extra = {name: sorted(index.keys() - manifest.keys())
             for name, index in (("baseline", baseline), ("candidate", candidate))}
    cases = []
    for case, (revision, intent) in sorted(manifest.items()):
        b, c = baseline.get(case), candidate.get(case)
        problems = []
        for run, record in (("baseline", b), ("candidate", c)):
            if record is None:
                problems.append(f"{run}_missing")
            elif record[0] != revision:
                problems.append(f"{run}_revision_mismatch")
        if problems:
            state = "ABSENT_EVIDENCE"
        elif b[1] != ("PASS" if intent == "must_keep" else "FAIL"):
            state = "BASELINE_CONTRADICTION"
        elif c[1] == "PASS":
            state = "PRESERVED" if intent == "must_keep" else "FIXED"
        else:
            state = "REGRESSION" if intent == "must_keep" else "UNFIXED"
        cases.append({"id": case, "revision": revision, "intent": intent,
                      "state": state, "baseline": b[1] if b and b[0] == revision else None,
                      "candidate": c[1] if c and c[0] == revision else None,
                      "evidence_issues": problems})
    counts = {state: sum(row["state"] == state for row in cases) for state in
              ("PRESERVED", "FIXED", "REGRESSION", "ABSENT_EVIDENCE",
               "BASELINE_CONTRADICTION", "UNFIXED")}
    clear = not any(extra.values()) and all(row["state"] in {"PRESERVED", "FIXED"} for row in cases)
    return {"decision": "READY" if clear else "HOLD",
            "matched": sum(not row["evidence_issues"] for row in cases),
            "expected": len(cases), "counts": counts,
            "unexpected_cases": extra, "cases": cases}


def unique_json_object(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"duplicate JSON key: {key}")
        seen[key] = value
    return seen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="local JSON replay export")
    args = parser.parse_args()
    try:
        with open(args.input, encoding="utf-8") as source:
            report = compare(json.load(source, object_pairs_hook=unique_json_object))
    except (OSError, ValueError, RecursionError) as error:
        print(f"invalid input: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["decision"] == "READY" else 1


if __name__ == "__main__":
    sys.exit(main())
