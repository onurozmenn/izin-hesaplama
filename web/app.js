const form = document.querySelector("#planner-form");
const submitButton = document.querySelector("#submit-button");
const submitLabel = submitButton.querySelector("span");
const errorMessage = document.querySelector("#error-message");
const results = document.querySelector("#results");
const millisecondsPerDay = 86_400_000;
const islamicEpoch = 1_948_439.5;
const monthNames = [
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
];
const weekdayNames = [
  "Pazartesi",
  "Salı",
  "Çarşamba",
  "Perşembe",
  "Cuma",
  "Cumartesi",
  "Pazar",
];
let holidayOverrides = {};

document.querySelector("#footer-year").textContent = new Date().getFullYear();
document.querySelector("#year").value = new Date().getFullYear() + 1;
submitButton.disabled = true;
fetch("./holiday-overrides.json")
  .then((response) => {
    if (!response.ok) throw new Error("Resmi tatil takvimi yüklenemedi.");
    return response.json();
  })
  .then((overrides) => {
    holidayOverrides = overrides;
    calculatePlan();
  })
  .catch((error) => {
    submitButton.disabled = false;
    showError(error.message);
  });

form.addEventListener("submit", (event) => {
  event.preventDefault();
  calculatePlan();
});

function calculatePlan() {
  errorMessage.hidden = true;
  submitButton.disabled = true;
  submitLabel.textContent = "Hesaplanıyor...";

  try {
    const year = Number(document.querySelector("#year").value);
    const maxLeaveDays = Number(document.querySelector("#max-leave-days").value);
    const countFridayDouble = document.querySelector("#friday-double").checked;
    if (!Number.isInteger(year) || year < 1900 || year > 2100) {
      throw new Error("Lütfen 1900 ile 2100 arasında bir yıl gir.");
    }
    if (!Number.isInteger(maxLeaveDays) || maxLeaveDays < 0 || maxLeaveDays > 60) {
      throw new Error("İzin bütçesi 0 ile 60 gün arasında olmalı.");
    }
    if (!Object.keys(holidayOverrides).length) {
      throw new Error("Resmi tatil takvimi henüz yüklenmedi.");
    }
    renderPlan(buildPlan(year, maxLeaveDays, countFridayDouble));
  } catch (error) {
    showError(error.message || "Bir hata oluştu. Lütfen tekrar dene.");
  } finally {
    submitButton.disabled = false;
    submitLabel.textContent = "En iyi planı bul";
  }
}

function buildPlan(year, maxLeaveDays, countFridayDouble) {
  const holidays = getHolidays(year);
  const halfDayHolidays = getHalfDayHolidays(year);
  const leaveDays = findEfficientLeaves(
    holidays,
    maxLeaveDays,
    countFridayDouble,
    year,
    halfDayHolidays,
  );
  const periods = calculateConsecutiveDays(leaveDays, holidays, halfDayHolidays);
  const leaveDaysUsed = leaveDays.reduce(
    (count, day) =>
      count +
      (halfDayHolidays.includes(day) ? 0.5 : 1) *
        (countFridayDouble && weekdayIndex(day) === 4 ? 2 : 1),
    0,
  );
  const allOffDays = new Set([...holidays, ...leaveDays]);

  for (let day = dayNumber(year, 1, 1); yearFromDay(day) === year; day += 1) {
    if (weekdayIndex(day) >= 5) allOffDays.add(day);
  }
  const totalDaysOff =
    allOffDays.size +
    halfDayHolidays.filter((day) => !allOffDays.has(day)).length * 0.5;

  return {
    year,
    leaveDaysUsed,
    totalDaysOff,
    leaves: leaveDays.map((day) => ({
      formatted: formatDate(day, true),
      leaveDays:
        (halfDayHolidays.includes(day) ? 0.5 : 1) *
        (countFridayDouble && weekdayIndex(day) === 4 ? 2 : 1),
    })),
    periods: periods.map((period) => ({
      start: formatDate(period[0]),
      end: formatDate(period.at(-1)),
      days: period.at(-1) - period[0] + 1,
      leaves: period
        .filter((day) => leaveDays.includes(day))
        .map((day) => ({
          formatted: formatDate(day, true),
          leaveDays:
            (halfDayHolidays.includes(day) ? 0.5 : 1) *
            (countFridayDouble && weekdayIndex(day) === 4 ? 2 : 1),
        })),
      halfDayHolidays: period
        .filter((day) => halfDayHolidays.includes(day))
        .map((day) => ({ formatted: formatDate(day, true) })),
    })),
  };
}

function getHolidays(year) {
  const holidays = new Set([
    dayNumber(year, 1, 1),
    dayNumber(year, 4, 23),
    dayNumber(year, 5, 1),
    dayNumber(year, 5, 19),
    dayNumber(year, 7, 15),
    dayNumber(year, 8, 30),
    dayNumber(year, 10, 29),
  ]);
  const override = holidayOverrides[String(year)];
  if (override) {
    addDateRange(holidays, override.ramadan.start, override.ramadan.days);
    addDateRange(holidays, override.eidAlAdha.start, override.eidAlAdha.days);
  } else {
    const islamicYear = islamicYearAtGregorianNewYear(year);
    for (let candidateYear = islamicYear - 1; candidateYear <= islamicYear + 1; candidateYear += 1) {
      addIslamicHoliday(holidays, candidateYear, 10, 1, 3, year);
      addIslamicHoliday(holidays, candidateYear, 12, 10, 4, year);
    }
  }

  return [...holidays].sort((a, b) => a - b);
}

function getHalfDayHolidays(year) {
  const override = holidayOverrides[String(year)];
  return override
    ? [override.ramadan.eve, override.eidAlAdha.eve]
        .filter(Boolean)
        .map((date) => {
          const [dateYear, month, day] = date.split("-").map(Number);
          return dayNumber(dateYear, month, day);
        })
        .filter((day) => weekdayIndex(day) < 5)
    : [];
}

function addDateRange(holidays, date, length) {
  const [year, month, day] = date.split("-").map(Number);
  const firstDay = dayNumber(year, month, day);
  for (let offset = 0; offset < length; offset += 1) {
    holidays.add(firstDay + offset);
  }
}

function addIslamicHoliday(holidays, year, month, day, length, selectedYear) {
  const firstDay = islamicToDayNumber(year, month, day);
  if (yearFromDay(firstDay) !== selectedYear) return;
  for (let offset = 0; offset < length; offset += 1) {
    holidays.add(firstDay + offset);
  }
}

function islamicYearAtGregorianNewYear(year) {
  const julianDay = Date.UTC(year, 0, 1) / millisecondsPerDay + 2_440_587.5;
  return Math.floor((30 * (julianDay - islamicEpoch) + 10_646) / 10_631);
}

function islamicToDayNumber(year, month, day) {
  const julianDay =
    day +
    Math.ceil(29.5 * (month - 1)) +
    (year - 1) * 354 +
    Math.floor((3 + 11 * year) / 30) +
    islamicEpoch -
    1;
  const julianDayNumber = Math.floor(julianDay + 0.5);
  const a = julianDayNumber + 32_044;
  const b = Math.floor((4 * a + 3) / 146_097);
  const c = a - Math.floor((146_097 * b) / 4);
  const d = Math.floor((4 * c + 3) / 1_461);
  const e = c - Math.floor((1_461 * d) / 4);
  const m = Math.floor((5 * e + 2) / 153);
  const gregorianDay = e - Math.floor((153 * m + 2) / 5) + 1;
  const gregorianMonth = m + 3 - 12 * Math.floor(m / 10);
  const gregorianYear = 100 * b + d - 4_800 + Math.floor(m / 10);
  return dayNumber(gregorianYear, gregorianMonth, gregorianDay);
}

function findEfficientLeaves(
  holidays,
  maxLeaves,
  countFridayDouble,
  year,
  halfDayHolidays,
) {
  const start = holidays[0] - 10;
  const end = holidays.at(-1) + 10;
  const holidaySet = new Set(holidays);
  const halfDaySet = new Set(halfDayHolidays);
  const clusters = [];
  let currentCluster = [];

  for (let day = start; day <= end; day += 1) {
    if (holidaySet.has(day) || weekdayIndex(day) >= 5) {
      currentCluster.push(day);
    } else if (currentCluster.length) {
      clusters.push(currentCluster);
      currentCluster = [];
    }
  }
  if (currentCluster.length) clusters.push(currentCluster);

  const potentialLeaves = [];
  for (let index = 0; index < clusters.length - 1; index += 1) {
    const clusterBefore = clusters[index];
    const clusterAfter = clusters[index + 1];
    const lastBefore = clusterBefore.at(-1);
    const firstAfter = clusterAfter[0];
    const gapDays = firstAfter - lastBefore - 1;
    let workingDays = 0;
    for (let offset = 1; offset <= gapDays; offset += 1) {
      if (weekdayIndex(lastBefore + offset) < 5) workingDays += 1;
    }

    if (workingDays > 7) continue;
    for (let day = lastBefore + 1; day < firstAfter; day += 1) {
      if (weekdayIndex(day) >= 5 || holidaySet.has(day)) continue;
      let score = 15 - workingDays;
      const daysBefore = clusterBefore.filter((item) => item >= day - 7).length;
      const daysAfter = clusterAfter.filter((item) => item <= day + 7).length;
      if (daysBefore + daysAfter >= 7) score += 5;
      if (daysBefore + daysAfter >= 10) score += 5;
      potentialLeaves.push({ day, score });
    }
  }

  potentialLeaves.sort((a, b) => b.score - a.score || a.day - b.day);
  const proposedLeaves = [];
  let leavesCount = 0;
  for (const candidate of potentialLeaves) {
    if (yearFromDay(candidate.day) !== year || leavesCount >= maxLeaves) continue;
    if (proposedLeaves.includes(candidate.day)) continue;
    const leaveCost =
      (halfDaySet.has(candidate.day) ? 0.5 : 1) *
      (countFridayDouble && weekdayIndex(candidate.day) === 4 ? 2 : 1);
    if (leavesCount + leaveCost > maxLeaves) continue;
    leavesCount += leaveCost;
    proposedLeaves.push(candidate.day);
  }
  return proposedLeaves.sort((a, b) => a - b);
}

function calculateConsecutiveDays(leaveDays, holidays, halfDayHolidays) {
  const allDays = new Set([...leaveDays, ...holidays, ...halfDayHolidays]);
  if (!allDays.size) return [];

  const sortedDays = [...allDays].sort((a, b) => a - b);
  for (let day = sortedDays[0] - 7; day <= sortedDays.at(-1) + 7; day += 1) {
    if (weekdayIndex(day) >= 5) allDays.add(day);
  }

  const consecutivePeriods = [];
  let currentPeriod = [];
  for (const day of [...allDays].sort((a, b) => a - b)) {
    if (!currentPeriod.length || day - currentPeriod.at(-1) === 1) {
      currentPeriod.push(day);
    } else {
      if (currentPeriod.length >= 3) consecutivePeriods.push(currentPeriod);
      currentPeriod = [day];
    }
  }
  if (currentPeriod.length >= 3) consecutivePeriods.push(currentPeriod);
  return consecutivePeriods;
}

function formatDate(day, includeWeekday = false) {
  const date = new Date(day * millisecondsPerDay);
  const formatted = `${String(date.getUTCDate()).padStart(2, "0")} ${monthNames[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
  if (!includeWeekday) return formatted;
  return `${formatted}, ${weekdayNames[weekdayIndex(day)]}`;
}

function dayNumber(year, month, day) {
  return Math.floor(Date.UTC(year, month - 1, day) / millisecondsPerDay);
}

function yearFromDay(day) {
  return new Date(day * millisecondsPerDay).getUTCFullYear();
}

function weekdayIndex(day) {
  return (new Date(day * millisecondsPerDay).getUTCDay() + 6) % 7;
}

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function dateParts(formatted) {
  const [date, weekday] = formatted.split(", ");
  return { date, weekday };
}

function renderPlan(plan) {
  document.querySelector("#results-year").textContent = plan.year;
  document.querySelector("#stat-leaves").textContent = formatNumber(plan.leaveDaysUsed);
  document.querySelector("#stat-periods").textContent = plan.periods.length;
  document.querySelector("#stat-longest").textContent = Math.max(
    0,
    ...plan.periods.map((period) => period.days),
  );
  document.querySelector("#stat-days-off").textContent = formatNumber(plan.totalDaysOff);
  document.querySelector("#leave-count").textContent =
    `${formatNumber(plan.leaveDaysUsed)} gün izin`;

  const leaveList = document.querySelector("#leave-list");
  leaveList.replaceChildren();
  if (plan.leaves.length === 0) {
    leaveList.append(
      createEmptyMessage("Bu yıl için izin bütçene uygun ek izin önerisi bulunamadı."),
    );
  } else {
    plan.leaves.forEach((leave) => {
      const { date, weekday } = dateParts(leave.formatted);
      const row = element("article", "leave-row");
      row.append(
        element("span", "date-mark", date.slice(0, 2)),
        makeDateCopy(date, weekday, leave.leaveDays),
      );
      leaveList.append(row);
    });
  }

  const periodList = document.querySelector("#period-list");
  periodList.replaceChildren();
  if (plan.periods.length === 0) {
    periodList.append(createEmptyMessage("Bu yıl için uzun tatil dönemi bulunamadı."));
  } else {
    plan.periods.forEach((period) => {
      const card = element("article", "period-card");
      const top = element("div", "period-top");
      top.append(
        element("span", "period-dates", `${period.start} – ${period.end}`),
        element("span", "period-duration", `${period.days} GÜN`),
      );

      const leaveTags = element("div", "period-leaves");
      if (period.leaves.length === 0 && period.halfDayHolidays.length === 0) {
        leaveTags.append(
          element(
            "span",
            "period-no-leave",
            "Ek izin gerekmiyor · hafta sonu / resmi tatil",
          ),
        );
      } else if (period.leaves.length === 0) {
        leaveTags.append(
          element("span", "period-no-leave", "Ek tam gün izin önerilmiyor"),
        );
      } else {
        period.leaves.forEach((leave) => {
          leaveTags.append(
            element(
              "span",
              "period-leave-chip",
              `${leave.formatted} · ${formatNumber(leave.leaveDays)} gün izin`,
            ),
          );
        });
      }
      period.halfDayHolidays.forEach((holiday) => {
        leaveTags.append(
          element(
            "span",
            "period-half-day-chip",
            `Arife (yarım gün resmi tatil): ${holiday.formatted}`,
          ),
        );
      });

      card.append(top, leaveTags);
      periodList.append(card);
    });
  }

  results.hidden = false;
}

function makeDateCopy(date, weekday, leaveDays) {
  const copy = element("span", "leave-row-copy");
  const leaveLabel = leaveDays === 0.5 ? "yarım gün izin" : `${formatNumber(leaveDays)} gün izin`;
  copy.append(
    element("strong", "", date),
    element("small", "", `${weekday} · ${leaveLabel}`),
  );
  return copy;
}

function formatNumber(number) {
  return number.toLocaleString("tr-TR", { maximumFractionDigits: 1 });
}

function createEmptyMessage(message) {
  return element("p", "empty-list", message);
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}
