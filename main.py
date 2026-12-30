import json
from datetime import date, datetime, timedelta
from pathlib import Path

from convertdate import islamic

from constants import CURRENT_YEAR, DEFAULT_LEAVE_DAYS, NEXT_YEAR
from getters import get_user_input

MONTH_NAMES_TR = (
    "Ocak",
    "Şubat",
    "Mart",
    "Nisan",
    "Mayıs",
    "Haziran",
    "Temmuz",
    "Ağustos",
    "Eylül",
    "Ekim",
    "Kasım",
    "Aralık",
)
WEEKDAY_NAMES_TR = (
    "Pazartesi",
    "Salı",
    "Çarşamba",
    "Perşembe",
    "Cuma",
    "Cumartesi",
    "Pazar",
)
HOLIDAY_OVERRIDES = json.loads(
    (Path(__file__).parent / "web" / "holiday-overrides.json").read_text(
        encoding="utf-8"
    )
)


def format_turkish_date(dt: date, include_weekday: bool = False) -> str:
    formatted = f"{dt.day:02d} {MONTH_NAMES_TR[dt.month - 1]} {dt.year}"
    if include_weekday:
        formatted += f", {WEEKDAY_NAMES_TR[dt.weekday()]}"
    return formatted


def get_ramadan_celebrations(year: int = CURRENT_YEAR) -> list[str]:
    """Get celebration dates of Ramadan."""
    override = HOLIDAY_OVERRIDES.get(str(year), {}).get("ramadan")
    if override:
        start = str_to_date(override["start"])
        return [
            (start + timedelta(days=offset)).isoformat()
            for offset in range(override["days"])
        ]

    islamic_year, _, _ = islamic.from_gregorian(year, 1, 1)
    date_range = []
    for candidate_year in range(islamic_year - 1, islamic_year + 2):
        eid_date = date(*islamic.to_gregorian(candidate_year, 10, 1))
        if eid_date.year == year:
            date_range.extend(
                (eid_date + timedelta(days=i)).isoformat() for i in range(3)
            )

    return date_range


def get_eid_al_adha_celebrations(year: int = CURRENT_YEAR) -> list[str]:
    """Get celebration dates of Eid al-Adha."""
    override = HOLIDAY_OVERRIDES.get(str(year), {}).get("eidAlAdha")
    if override:
        start = str_to_date(override["start"])
        return [
            (start + timedelta(days=offset)).isoformat()
            for offset in range(override["days"])
        ]

    islamic_year, _, _ = islamic.from_gregorian(year, 1, 1)
    date_range = []
    for candidate_year in range(islamic_year - 1, islamic_year + 2):
        eid_date = date(*islamic.to_gregorian(candidate_year, 12, 10))
        if eid_date.year == year:
            date_range.extend(
                (eid_date + timedelta(days=i)).isoformat() for i in range(4)
            )
    return date_range


def get_half_day_holidays(year: int) -> list[str]:
    """Get officially observed half-day holiday dates for the given year."""
    overrides = HOLIDAY_OVERRIDES.get(str(year), {})
    return [
        holiday["eve"]
        for holiday in (overrides.get("ramadan"), overrides.get("eidAlAdha"))
        if holiday
        and "eve" in holiday
        and str_to_date(holiday["eve"]).weekday() < 5
    ]


def get_holidays(year: int) -> dict[str, str | list[str]]:
    """Get all holidays for the given year."""
    return {
        "Yılbaşı": f"{year}-01-01",
        "Ramazan Bayramı": get_ramadan_celebrations(year),
        "Ulusal Egemenlik ve Çocuk Bayramı": f"{year}-04-23",
        "İşçi Bayramı": f"{year}-05-01",
        "Gençlik ve Spor Bayramı": f"{year}-05-19",
        "Kurban Bayramı": get_eid_al_adha_celebrations(year),
        "Demokrasi ve Milli Birlik Günü": f"{year}-07-15",
        "Zafer Bayramı": f"{year}-08-30",
        "Cumhuriyet Bayramı": f"{year}-10-29",
    }


def str_to_date(date_str: str) -> date:
    return datetime.strptime(date_str, "%Y-%m-%d").date()


def find_efficient_leaves(
    holiday_dates: list[str | list[str]],
    max_leaves: int = DEFAULT_LEAVE_DAYS,
    count_friday_double: bool = False,
    year: int | None = None,
    half_day_holidays: list[date] | None = None,
) -> list[date]:
    """Find efficient leave days based on holidays and weekends."""
    all_holiday_dates = set()
    half_day_holiday_dates = set(half_day_holidays or [])

    # Convert all holidays to datetime objects
    for dates in holiday_dates:
        if isinstance(dates, list):
            for date in dates:
                all_holiday_dates.add(str_to_date(date))
        else:
            all_holiday_dates.add(str_to_date(dates))

    # Generate all possible leave opportunities with scoring
    potential_leaves = []
    sorted_dates = sorted(list(all_holiday_dates))

    # First, identify all holiday clusters (including weekends)
    clusters = []
    current_cluster = set()

    start_date = min(sorted_dates) - timedelta(days=10)
    end_date = max(sorted_dates) + timedelta(days=10)
    current = start_date

    # Build initial clusters including weekends
    while current <= end_date:
        is_off = False
        if current in all_holiday_dates or current.weekday() >= 5:
            is_off = True

        if is_off:
            current_cluster.add(current)
        elif current_cluster:
            clusters.append(current_cluster)
            current_cluster = set()

        current += timedelta(days=1)

    if current_cluster:
        clusters.append(current_cluster)

    # Find gaps between clusters that are worth bridging
    for i in range(len(clusters) - 1):
        cluster1 = max(clusters[i])
        cluster2 = min(clusters[i + 1])
        gap_days = (cluster2 - cluster1).days - 1
        working_days = sum(
            1
            for d in range(1, gap_days + 1)
            if (cluster1 + timedelta(days=d)).weekday() < 5
        )

        # More aggressive bridging - consider gaps up to 7 working days
        if working_days <= 7:
            current = cluster1 + timedelta(days=1)
            while current < cluster2:
                if current.weekday() < 5 and current not in all_holiday_dates:
                    # Score based on potential for long stretches
                    score = 15 - working_days  # Higher score for smaller gaps

                    # Bonus points for creating longer consecutive periods
                    days_before = sum(
                        1 for d in clusters[i] if d >= current - timedelta(days=7)
                    )
                    days_after = sum(
                        1 for d in clusters[i + 1] if d <= current + timedelta(days=7)
                    )

                    if days_before + days_after >= 7:  # If potential for week+ stretch
                        score += 5
                    if days_before + days_after >= 10:  # If potential for 10+ days
                        score += 5

                    potential_leaves.append((current, score))
                current += timedelta(days=1)

    # Sort by score (higher is better) and select best days
    potential_leaves.sort(key=lambda x: (-x[1], x[0]))
    proposed_leaves = []
    leaves_count = 0

    # Take days that create longest stretches first
    for date, _ in potential_leaves:
        if year is not None and date.year != year:
            continue
        if leaves_count >= max_leaves:
            break
        if date not in proposed_leaves:
            leave_cost = 0.5 if date in half_day_holiday_dates else 1
            if count_friday_double and date.weekday() == 4:  # Friday
                leave_cost *= 2
            if leaves_count + leave_cost > max_leaves:
                continue
            leaves_count += leave_cost
            proposed_leaves.append(date)
    return sorted(proposed_leaves)


def calculate_consecutive_days(
    proposed_leaves: list[date],
    all_holidays: list[date],
    half_day_holidays: list[date] | None = None,
) -> list[list[date]]:
    """Calculate consecutive days from proposed leaves and all holidays."""
    consecutive_periods = []
    current_period = []

    # Combine all dates including weekends
    all_dates = set()

    # Add all holidays and proposed leaves
    all_dates.update(proposed_leaves)
    all_dates.update(all_holidays)
    all_dates.update(half_day_holidays or [])

    # Add all weekends between min and max dates
    if all_dates:
        start_date = min(all_dates) - timedelta(days=7)  # Look back one week
        end_date = max(all_dates) + timedelta(days=7)  # Look ahead one week
        current = start_date

        while current <= end_date:
            if current.weekday() >= 5:  # Saturday or Sunday
                all_dates.add(current)
            current += timedelta(days=1)

    # Sort all dates
    all_dates = sorted(list(all_dates))

    # Find consecutive periods
    for dt in all_dates:
        if not current_period:
            current_period = [dt]
        else:
            prev_date = current_period[-1]
            if (dt - prev_date).days == 1:
                current_period.append(dt)
            else:
                if len(current_period) >= 3:  # Only keep periods of 3+ days
                    consecutive_periods.append(current_period)
                current_period = [dt]

    if current_period and len(current_period) >= 3:
        consecutive_periods.append(current_period)

    return consecutive_periods


def main():
    """Main function to calculate efficient leave days and display statistics."""
    max_leaves = get_user_input(
        "Maksimum izin günü sayısını girin (varsayılan 14 gün): ", 14, int
    )

    is_friday_double = get_user_input(
        "Cuma günleri 2 iş gün olarak sayılsın mı? (e/h, varsayılan h): ", False
    )
    count_friday_double = is_friday_double == "e"

    year = get_user_input(
        f"Hangi yıl için izinleri hesaplamak istersiniz? (varsayılan: {NEXT_YEAR}): ",
        NEXT_YEAR,
        int,
    )

    holidays = list(get_holidays(year).values())
    half_day_holidays = [
        str_to_date(dt) for dt in get_half_day_holidays(year)
    ]
    proposed_leaves = find_efficient_leaves(
        holidays, max_leaves, count_friday_double, year, half_day_holidays
    )

    # Calculate actual used days considering Friday double counting
    used_days = sum(
        (0.5 if dt in half_day_holidays else 1)
        * (2 if count_friday_double and dt.weekday() == 4 else 1)
        for dt in proposed_leaves
    )

    print(
        f"\n{year} için Önerilen İzin Günleri ({max_leaves} günün {used_days} günü kullanılıyor):"
    )
    print(
        "\n".join(
            [
                f"- {format_turkish_date(dt, True)}"
                + (" (0,5 gün izin)" if dt in half_day_holidays else "")
                for dt in proposed_leaves
            ]
        )
    )

    all_holidays = [
        str_to_date(date)
        for holiday in holidays
        for date in (holiday if isinstance(holiday, list) else [holiday])
    ]

    # Toplam tatil günlerini hesapla
    all_off_days = set()

    # Tüm haftasonlarını ekle
    current = date(year, 1, 1)
    end = date(year, 12, 31)
    while current <= end:
        if current.weekday() >= 5:  # Cumartesi veya Pazar
            all_off_days.add(current)
        current += timedelta(days=1)

    # Resmi tatiller ve önerilen izinleri ekle
    all_off_days.update(all_holidays)
    all_off_days.update(proposed_leaves)
    total_off_days = len(all_off_days) + sum(
        0.5 for dt in half_day_holidays if dt not in all_off_days
    )

    consecutive_periods = calculate_consecutive_days(
        proposed_leaves, all_holidays, half_day_holidays
    )

    print("\nUzun Hafta Sonu/Tatil Dönemleri:")
    total_consecutive_days = 0
    for period in consecutive_periods:
        start = period[0]
        end = period[-1]
        days = (end - start).days + 1
        total_consecutive_days += days
        leave_dates = [dt for dt in period if dt in proposed_leaves]
        leave_text = (
            ", ".join(
                format_turkish_date(dt)
                + (" (0,5 gün)" if dt in half_day_holidays else "")
                for dt in leave_dates
            )
            if leave_dates
            else "İzin gerekmiyor"
        )
        print(
            f"- {format_turkish_date(start)} ile {format_turkish_date(end)} arası: "
            f"{days} gün (Alınacak izin günleri: {leave_text})",
        )
        partial_holidays = [dt for dt in period if dt in half_day_holidays]
        if partial_holidays:
            print(
                "  Arefe yarım günleri: "
                + ", ".join(
                    format_turkish_date(dt, True) for dt in partial_holidays
                )
            )

    print(f"\nToplam ardışık tatil günleri: {total_consecutive_days}")
    print(
        f"{year} yılı içerisinde bulunan toplam tatil günleri "
        f"(tüm haftasonları + resmi tatiller + izinler): {total_off_days:g}"
    )


if __name__ == "__main__":
    main()
