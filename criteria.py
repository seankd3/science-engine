"""Compare a fixed threshold on two sets of integers. No executable rules."""

import network
from roundcheck import encode, fields, receipt, text
from verify import load, require


def integer(n, low=0, high=10**15):
    return type(n) is int and low <= n <= high


def evaluate(rule, values):
    """Return None for impossible measurements, reject malformed criteria."""
    kind = rule["kind"]
    text(rule["question"], 10)
    if kind == "within":
        fields(
            rule,
            {
                "kind",
                "question",
                "labels",
                "minimum",
                "maximum",
                "tolerance",
                "required",
            },
        )
        lo, hi = rule["minimum"], rule["maximum"]
        labels = rule["labels"]
        fields(labels, set(values))
        require(
            integer(lo, -(10**15))
            and integer(hi, lo)
            and integer(rule["tolerance"])
            and integer(rule["required"], 1, len(labels))
            and all(integer(n, lo, hi) for n in labels.values()),
            "invalid tolerance criterion",
        )
        if not all(integer(n, lo, hi) for n in values.values()):
            return None
        checks = {k: abs(v - labels[k]) <= rule["tolerance"] for k, v in values.items()}
        required = rule["required"]
    elif kind == "rates":
        fields(rule, {"kind", "question", "groups", "percent", "maximum"})
        groups = rule["groups"]
        require(
            type(groups) is dict
            and 1 <= len(groups) <= 4
            and integer(rule["percent"], 1, 100)
            and integer(rule["maximum"], 1),
            "invalid rate criterion",
        )
        keys = []
        for group, pair in groups.items():
            text(group, 1, 40)
            fields(pair, {"hits", "total"})
            keys.extend([pair["hits"], pair["total"]])
        require(
            all(type(k) is str for k in keys)
            and len(keys) == len(values)
            and set(keys) == set(values),
            "use every measure once",
        )
        checks = {}
        for group, pair in groups.items():
            h, n = values[pair["hits"]], values[pair["total"]]
            if not integer(n, 1, rule["maximum"]) or not integer(h, 0, n):
                return None
            checks[group] = 100 * h >= rule["percent"] * n
        required = len(groups)
    else:
        raise ValueError("unknown criterion")
    passed = sum(checks.values())
    return dict(
        checks=checks, passed=passed, required=required, meets_target=passed >= required
    )


def validate(doc, pin, values):
    fields(doc, {"check", "rule"})
    require(
        doc["check"] == pin and len(encode(doc)) <= network.MAX_CRITERION,
        "wrong criterion or size",
    )
    require(evaluate(doc["rule"], values) is not None, "invalid reference measurements")
    return doc


def read(api, name, pin, values):
    item = api.index["repeats"][name]
    if "criterion" not in item:
        return None

    path = f"repeats/{name}/criterion.json"
    network.size(item["criterion"], path, network.MAX_CRITERION)
    raw = api.checked(item["criterion"], path)
    doc = validate(load(raw), pin, values)
    require(encode(doc) == raw, "noncanonical criterion")
    return doc


def summary(doc, expected):
    return dict(
        sha256=receipt(doc),
        question=doc["rule"]["question"],
        reference=evaluate(doc["rule"], expected),
    )


def contrast(doc, baseline, values):
    result = evaluate(doc["rule"], values)
    return dict(
        returned=result,
        changed=None
        if result is None
        else baseline["reference"]["meets_target"] != result["meets_target"],
        status="invalid_measurements" if result is None else "compared",
    )


def effect(doc, expected, values):
    if doc is None:
        return {}
    baseline = summary(doc, expected)
    return dict(criterion={**baseline, **contrast(doc, baseline, values)})
