import csv
import json
import os
import urllib.request
from datetime import datetime, timedelta
from icalendar import Calendar, Event

# Настройка квартир и их источников (.ics ссылок)
APARTMENTS = {
    "amalenau": [
        "https://sutochno.ru/calendar/ical/9e55b04a79fbda19c70cd324f2e25efd275e107.ics",
    ],
    "centre": [
        "https://sutochno.ru/calendar/ical/5de27b158aba4ff7c327111d9bb5f05fbed7525.ics",
    ],
    "svetlogorsk": [
        "https://sutochno.ru/calendar/ical/5f2ce210d7f7f6c43b48891e5ebeed2b78653b0.ics",
    ],
}

APARTMENT_LABELS = {
    "amalenau": "Amalenau",
    "centre": "Centre",
    "svetlogorsk": "Svetlogorsk",
}

os.makedirs("cal", exist_ok=True)
all_bookings_json = {}

# Собираем даты выезда отдельно для каждой квартиры
cleaning_by_apt = {apt_name: set() for apt_name in APARTMENTS}

for apt_name, urls in APARTMENTS.items():
    booked_dates = set()
    merged_cal = Calendar()
    merged_cal.add("prodid", "-//Rental Sync//mxm.dk//")
    merged_cal.add("version", "2.0")

    for url in urls:
        if not url.startswith("http"):
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as response:
                cal_data = response.read()

            cal = Calendar.from_ical(cal_data)
            for component in cal.walk():
                if component.name == "VEVENT":
                    dtstart = component.get("dtstart").dt
                    dtend = component.get("dtend").dt

                    # Приводим к формату date (без времени)
                    if isinstance(dtstart, datetime):
                        dtstart = dtstart.date()
                    if isinstance(dtend, datetime):
                        dtend = dtend.date()

                    # Заполняем список занятых дней (день выезда не считаем занятым для ночи)
                    curr = dtstart
                    while curr < dtend:
                        booked_dates.add(curr.strftime("%Y-%m-%d"))
                        curr += timedelta(days=1)

                    # Фиксируем дату выезда для отдельного календаря уборок квартиры
                    if dtend > dtstart:
                        cleaning_by_apt[apt_name].add(dtend)

                    # Добавляем событие в общий .ics файл для площадок
                    event = Event()
                    event.add("summary", "Занято")
                    event.add("dtstart", dtstart)
                    event.add("dtend", dtend)
                    event.add("uid", f"{apt_name}-{dtstart}-{dtend}@sync")
                    merged_cal.add_component(event)
        except Exception as e:
            print(f"Ошибка при чтении {url}: {e}")

    # Сохраняем отсортированный список дат для JSON сайта
    all_bookings_json[apt_name] = sorted(list(booked_dates))

    # Сохраняем единый .ics файл для этой квартиры
    with open(f"cal/{apt_name}.ics", "wb") as f:
        f.write(merged_cal.to_ical())

# Формируем три отдельных .ics файла уборок по каждой квартире
for apt_name, checkout_dates in cleaning_by_apt.items():
    apt_title = APARTMENT_LABELS.get(apt_name, apt_name)
    apt_clean_cal = Calendar()
    apt_clean_cal.add("prodid", f"-//KLDapartments//Cleaning {apt_title}//RU")
    apt_clean_cal.add("version", "2.0")
    apt_clean_cal.add("x-wr-calname", f"Уборки: {apt_title}")

    for checkout_date in sorted(checkout_dates):
        clean_event = Event()
        clean_event.add("summary", f"Уборка: {apt_title}")
        clean_event.add("dtstart", checkout_date)
        # Для события на весь день DTEND ставим на следующий день
        clean_event.add("dtend", checkout_date + timedelta(days=1))
        clean_event.add(
            "uid",
            f"clean-{apt_name}-{checkout_date.strftime('%Y%m%d')}@kldapartments",
        )
        apt_clean_cal.add_component(clean_event)

    with open(f"cal/cleaning_{apt_name}.ics", "wb") as f:
        f.write(apt_clean_cal.to_ical())

# Сохраняем общий JSON для сайта
with open("cal/bookings.json", "w", encoding="utf-8") as f:
    json.dump(all_bookings_json, f, ensure_ascii=False, indent=2)

# Считаем количество занятых дней по месяцам для каждой квартиры
monthly_rows = []
for apt_name in APARTMENTS:
    month_counts = {}
    for date_str in all_bookings_json.get(apt_name, []):
        month_key = date_str[:7]
        month_counts[month_key] = month_counts.get(month_key, 0) + 1

    for month_key in sorted(month_counts.keys()):
        monthly_rows.append([month_key, apt_name, month_counts[month_key]])

monthly_rows.sort(key=lambda r: (r[0], r[1]))

with open("cal/monthly_days.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["month", "apartment", "days_booked"])
    writer.writerows(monthly_rows)

print("Синхронизация успешно завершена!")
