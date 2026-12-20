"""Extract daily practice windows from one NDBC historical station-year."""

import gzip
import io
import re
import zlib
from datetime import date, datetime, timedelta

from verify import require

FORMAT = "ndbc-stdmet-gzip-v1"
SOURCE = re.compile(
    r"https://www\.ndbc\.noaa\.gov/data/historical/stdmet/([0-9]{5})h([12][0-9]{3})\.txt\.gz"
)
HOURS = (0, 1, 2, 3, 4, 5, 11)
LIMIT = 8 * 1024 * 1024


def observations(raw, year):
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as src:
            content = src.read(LIMIT + 1)
    except (OSError, EOFError, zlib.error) as exc:
        raise ValueError("invalid NDBC archive") from exc
    require(len(content) <= LIMIT, "expanded archive too large")
    lines = io.StringIO(content.decode("ascii"))
    header = lines.readline().split()
    units = lines.readline().split()
    require(
        header[:9] == "#YY MM DD hh mm WDIR WSPD GST WVHT".split()
        and len(units) == len(header)
        and units[:9] == "#yr mo dy hr mn degT m/s m/s m".split(),
        "expected historical WVHT in metres",
    )
    previous = None
    for line in lines:
        row = line.split()
        require(
            len(row) == len(header)
            and re.fullmatch(r"[0-9]{4}( [0-9]{2}){4}", " ".join(row[:5])),
            "bad station row",
        )
        stamp = datetime(*map(int, row[:5]))
        require(
            stamp.year == year and (previous is None or previous < stamp),
            "out of year, duplicate or unordered time",
        )
        previous = stamp
        value = row[8]
        require(re.fullmatch(r"[0-9]{1,2}\.[0-9]{2}", value), "invalid WVHT")
        cm = int(value.replace(".", ""))
        require(cm <= 9900, "out of range WVHT")
        yield stamp, None if cm == 9900 else cm


def windows(url, raw):
    source = SOURCE.fullmatch(url)
    require(source, "expected NDBC station-year URL")
    station, year = source[1], int(source[2])
    readings = {}
    rows = missing = 0
    for stamp, value in observations(raw, year):
        rows += 1
        missing += value is None
        if stamp.minute == 40 and stamp.hour in HOURS:
            readings[stamp] = value
    cases, truth, excluded = {}, {}, {}
    day = date(year, 1, 1)
    while day.year == year:
        case = day.isoformat()
        times = [datetime(year, day.month, day.day, h, 40) for h in HOURS]
        gaps = {
            t.strftime("%H:%M"): ("missing WVHT" if t in readings else "no row")
            for t in times
            if readings.get(t) is None
        }
        if gaps:
            excluded[case] = gaps
        else:
            cases[case] = dict(
                station=station,
                history_cm=[readings[t] for t in times[:-1]],
                target_utc=case + "T11:40:00Z",
            )
            truth[case] = readings[times[-1]]
        day += timedelta(days=1)
    coverage = dict(
        station=station,
        year=year,
        rows=rows,
        missing_wvht=missing,
        days=len(cases) + len(excluded),
        included=len(cases),
        excluded=excluded,
    )
    return cases, truth, coverage
