import json
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from constants import NEXT_YEAR
from main import (
    calculate_consecutive_days,
    find_efficient_leaves,
    format_turkish_date,
    get_half_day_holidays,
    get_holidays,
    str_to_date,
)

WEB_DIR = Path(__file__).parent / "web"
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/holiday-overrides.json": ("holiday-overrides.json", "application/json; charset=utf-8"),
}


def calculate_plan(year: int, max_leaves: int, count_friday_double: bool) -> dict:
    holiday_values = list(get_holidays(year).values())
    holidays = [
        str_to_date(holiday)
        for value in holiday_values
        for holiday in (value if isinstance(value, list) else [value])
    ]
    half_day_holidays = [
        str_to_date(holiday) for holiday in get_half_day_holidays(year)
    ]
    leave_dates = find_efficient_leaves(
        holiday_values, max_leaves, count_friday_double, year, half_day_holidays
    )
    periods = calculate_consecutive_days(leave_dates, holidays, half_day_holidays)
    weekday_count = sum(
        (0.5 if leave in half_day_holidays else 1)
        * (2 if count_friday_double and leave.weekday() == 4 else 1)
        for leave in leave_dates
    )

    all_off_dates = set(holidays) | set(leave_dates)
    current = date(year, 1, 1)
    while current.year == year:
        if current.weekday() >= 5:
            all_off_dates.add(current)
        current = date.fromordinal(current.toordinal() + 1)
    total_days_off = len(all_off_dates) + sum(
        0.5 for holiday in half_day_holidays if holiday not in all_off_dates
    )

    return {
        "year": year,
        "leaveDaysUsed": weekday_count,
        "maxLeaveDays": max_leaves,
        "totalDaysOff": total_days_off,
        "totalConsecutiveDays": sum(
            (period[-1] - period[0]).days + 1 for period in periods
        ),
        "leaves": [
            {
                "date": leave.isoformat(),
                "formatted": format_turkish_date(leave, True),
                "leaveDays": (
                    0.5 if leave in half_day_holidays else 1
                )
                * (2 if count_friday_double and leave.weekday() == 4 else 1),
            }
            for leave in leave_dates
        ],
        "periods": [
            {
                "start": format_turkish_date(period[0]),
                "end": format_turkish_date(period[-1]),
                "days": (period[-1] - period[0]).days + 1,
                "leaves": [
                    {
                        "date": leave.isoformat(),
                        "formatted": format_turkish_date(leave, True),
                        "leaveDays": (
                            0.5 if leave in half_day_holidays else 1
                        )
                        * (2 if count_friday_double and leave.weekday() == 4 else 1),
                    }
                    for leave in period
                    if leave in leave_dates
                ],
                "halfDayHolidays": [
                    {
                        "date": holiday.isoformat(),
                        "formatted": format_turkish_date(holiday, True),
                    }
                    for holiday in period
                    if holiday in half_day_holidays
                ],
            }
            for period in periods
        ],
    }


class PlannerHandler(BaseHTTPRequestHandler):
    def send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/api/defaults":
            self.send_json({"year": NEXT_YEAR, "maxLeaveDays": 14})
            return

        static_file = STATIC_FILES.get(path)
        if static_file is None:
            self.send_error(404)
            return

        filename, content_type = static_file
        body = (WEB_DIR / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/calculate":
            self.send_error(404)
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length > 4096:
            self.send_json({"error": "İstek çok büyük."}, 413)
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
            if not isinstance(payload, dict):
                raise ValueError
            year = payload.get("year")
            max_leaves = payload.get("maxLeaveDays")
            count_friday_double = payload.get("countFridayDouble")
            if (
                type(year) is not int
                or not 1900 <= year <= 2100
                or type(max_leaves) is not int
                or not 0 <= max_leaves <= 60
                or type(count_friday_double) is not bool
            ):
                raise ValueError
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            self.send_json(
                {"error": "Yıl, izin günü sayısı veya cuma seçeneği geçersiz."},
                400,
            )
            return

        self.send_json(calculate_plan(year, max_leaves, count_friday_double))


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), PlannerHandler)
    print("İzin planlayıcı hazır: http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatılıyor.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
