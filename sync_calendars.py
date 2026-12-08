import json
import os
import urllib.request
from datetime import datetime, timedelta
from icalendar import Calendar, Event

# Настройка квартир и их источников (.ics ссылок)
APARTMENTS = {
    "amalenau": [
        #ССЫЛКА_НА_GOOGLE_CALENDAR_AMALENAU
        "https://calendar.google.com/calendar/ical/dd27565757366cca603052a3e078b7d4750665783ea45a4a13f7fb7177026e50%40group.calendar.google.com/private-4ceb235401e8af6b1adf1f2ee9ca8d1c/basic.ics",
        "ССЫЛКА_С_АВИТО_AMALENAU",
        "ССЫЛКА_С_СУТОЧНО_AMALENAU",
    ],
    "centre": [
        "ССЫЛКА_НА_GOOGLE_CALENDAR_CENTRE",
        "ССЫЛКА_С_АВИТО_CENTRE",
    ],
    "svetlogorsk": [
        "ССЫЛКА_НА_GOOGLE_CALENDAR_SVETLOGORSK",
    ]
}

os.makedirs("cal", exist_ok=True)
all_bookings_json = {}

for apt_name, urls in APARTMENTS.items():
    booked_dates = set()
    merged_cal = Calendar()
    merged_cal.add('prodid', '-//Rental Sync//mxm.dk//')
    merged_cal.add('version', '2.0')

    for url in urls:
        if not url.startswith("http"):
            continue
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=15) as response:
                cal_data = response.read()
            
            cal = Calendar.from_ical(cal_data)
            for component in cal.walk():
                if component.name == "VEVENT":
                    dtstart = component.get('dtstart').dt
                    dtend = component.get('dtend').dt
                    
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

                    # Добавляем событие в общий .ics файл для площадок
                    event = Event()
                    event.add('summary', 'Занято')
                    event.add('dtstart', dtstart)
                    event.add('dtend', dtend)
                    event.add('uid', f"{apt_name}-{dtstart}-{dtend}@sync")
                    merged_cal.add_component(event)
        except Exception as e:
            print(f"Ошибка при чтении {url}: {e}")

    # Сохраняем отсортированный список дат для JSON сайта
    all_bookings_json[apt_name] = sorted(list(booked_dates))

    # Сохраняем единый .ics файл для этой квартиры
    with open(f"cal/{apt_name}.ics", "wb") as f:
        f.write(merged_cal.to_ical())

# Сохраняем общий JSON для сайта
with open("cal/bookings.json", "w", encoding="utf-8") as f:
    json.dump(all_bookings_json, f, ensure_ascii=False, indent=2)

print("Синхронизация успешно завершена!")
