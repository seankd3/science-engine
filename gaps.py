"""Compare observed daily peaks at identical clock positions. No imputation."""

from datetime import datetime, timedelta
from fractions import Fraction

from roundcheck import receipt
from verify import require


def mean(total, n):
    """Keep exact tick-scale values, including nonterminating fractions."""
    return str(total / n) if n else None


def summary(start, step, slots):
    longest = run = 0
    first = None
    for i, value in enumerate(slots):
        run = 0 if type(value) is int else run + 1
        if run > longest:
            longest = run
            first = i + 1 - run
    when = start + timedelta(seconds=first * step) if first is not None else None
    return dict(
        longest_run=longest, first_start=when.isoformat() + "Z" if when else None
    )


def compare(start, step, slots):
    """Use full UTC grid days and controls within the same calendar month."""
    width, remainder = divmod(86400, step)
    if remainder or width < 2:
        return dict(
            status="need at least two slots per day at an interval dividing 86400 seconds"
        )
    midnight = start.replace(hour=0, minute=0, second=0)
    phase = int((start - midnight).total_seconds()) // step
    first = min(len(slots), (-phase) % width)
    count, tail = divmod(len(slots) - first, width)
    groups = {}
    for pos in range(first, first + count * width, width):
        day = (start + timedelta(seconds=pos * step)).date().isoformat()
        groups.setdefault(day[:7], []).append((day, slots[pos : pos + width]))
    totals = {}
    months = {}
    dates = {}
    for month, rows in groups.items():
        controls = []
        candidates = []
        for date, values in rows:
            missing = [i for i, v in enumerate(values) if type(v) is not int]
            if not missing:
                controls.append(values)
            elif len(missing) == 1:
                candidates.append((date, values, missing[0]))
        # Cache the sum of maxima across complete days for each distinct mask.
        masked = {}
        n = len(controls)
        total = Fraction()
        for day, values, index in candidates:
            if index not in masked:
                masked[index] = sum(
                    max(row[:index] + row[index + 1 :]) for row in controls
                )
            observed = max(values[:index] + values[index + 1 :])
            dates[day] = dict(
                slot=index,
                status=values[index],
                peak=observed,
                control_sum=masked[index] if n else None,
            )
            if n:
                total += observed - Fraction(masked[index], n)
        matched = len(candidates) if n else 0
        totals[month] = total
        months[month] = dict(
            complete=n,
            one_gap=len(candidates),
            multiple=len(rows) - n - len(candidates),
            matched=matched,
            mean_ticks=mean(total, matched),
        )
    total = sum(totals.values(), Fraction())
    matched = sum(row["matched"] for row in months.values())
    omissions = []
    for month, row in months.items():
        size = matched - row["matched"]
        rest = total - totals[month]
        row["without_month_ticks"] = mean(rest, size)
        if size:
            omissions.append(rest / size)
    return dict(
        status="compared" if matched else "no matched dates",
        slots_per_day=width,
        leading_slots=first,
        trailing_slots=tail,
        complete=sum(row["complete"] for row in months.values()),
        multiple=sum(row["multiple"] for row in months.values()),
        one_gap=len(dates),
        matched=matched,
        unmatched=len(dates) - matched,
        control_days_used=sum(
            row["complete"] for row in months.values() if row["matched"]
        ),
        mean_ticks=mean(total, matched),
        positive=total > 0 if matched else None,
        omission_range_ticks=[str(min(omissions)), str(max(omissions))]
        if omissions
        else None,
        months=months,
        dates=dates,
    )


def audit(info, slots):
    spec = info["definition"]
    require(receipt(slots) == info["samples_sha256"], "changed measurements")
    start = datetime.fromisoformat(spec["start"].removesuffix("Z"))
    step = spec["step_seconds"]
    return dict(
        protocol="science-engine/gaps-1",
        series=receipt(info),
        quantity=spec["quantity"],
        unit=spec["unit"],
        places=spec["places"],
        coverage=info["coverage"],
        longest_gap=summary(start, step, slots),
        comparison=compare(start, step, slots),
        scope="Observed maxima in ticks, one-gap date minus same-month complete dates with that position hidden. Reused controls. No inference about missing values or cause.",
    )
