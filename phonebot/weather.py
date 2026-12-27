import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class HourlyWeather:
    hour: str
    temperature: int
    precipitation: int
    condition_desc: str


@dataclass(frozen=True)
class DayWeather:
    date: str
    temp_min: int
    temp_max: int
    summary: str
    precipitation: int
    precip_type: str


_weather_cache: Optional[Tuple[float, List[DayWeather], List[HourlyWeather]]] = None
WEATHER_CACHE_TTL_SECONDS = 600


def condition_to_text(condition: int, precip: int) -> str:
    if condition in (400, 422, 432):
        return "сніг"
    if condition in (410, 411, 412, 420, 421, 430, 431):
        return "дощ/сніг" if precip > 30 else "мінлива хмарність"
    if precip > 50:
        return "опади"
    return "ясно/хмарно"


def fetch_mizhhiria_weather() -> Tuple[List[DayWeather], List[HourlyWeather]]:
    global _weather_cache
    now = time.time()
    if _weather_cache is not None:
        cached_time, cached_days, cached_hourly = _weather_cache
        if now - cached_time < WEATHER_CACHE_TTL_SECONDS:
            return cached_days, cached_hourly

    tz = timezone(timedelta(hours=2))
    today_str = datetime.now(tz).strftime("%Y-%m-%d")
    url = f"https://sinoptik.ua/pohoda/mizhhirskyi-raion-mizhhiria/{today_str}"
    
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "uk-UA,uk;q=0.9",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            html = response.read().decode("utf-8", errors="replace")
            
        marker = 'id="preloaded-state">'
        start_idx = html.find(marker)
        if start_idx == -1:
            return [], []
        start_idx += len(marker)
        
        end_idx = html.find("</script>", start_idx)
        if end_idx == -1:
            return [], []
            
        json_str = html[start_idx:end_idx].strip()
        if json_str.endswith("."):
            json_str = json_str[:-1]
            
        data = json.loads(json_str)
        forecast_list = data.get("weather", {}).get("data", {}).get("forecast", [])
        if not isinstance(forecast_list, list):
            return [], []
            
        days_results: List[DayWeather] = []
        for item in forecast_list[:3]:  # Today + 2 days
            if not isinstance(item, dict):
                continue
            date_val = str(item.get("date", ""))
            temp_dict = item.get("temperature", {})
            t_min = int(temp_dict.get("min", 0))
            t_max = int(temp_dict.get("max", 0))
            verbal = item.get("verbal", {})
            summary = str(verbal.get("generic", "Без описів"))
            
            hours = item.get("hours", [])
            precip = 0
            condition = item.get("condition", 0)
            if hours and isinstance(hours, list) and isinstance(hours[0], dict):
                precip = int(hours[0].get("precipitation", 0))
                condition = int(hours[0].get("condition", condition))

            ptype = condition_to_text(condition, precip)
            days_results.append(
                DayWeather(
                    date=date_val,
                    temp_min=t_min,
                    temp_max=t_max,
                    summary=summary,
                    precipitation=precip,
                    precip_type=ptype,
                )
            )

        # Parse hourly for next 24h (from today's hours list, filtering every 3 hours)
        hourly_results: List[HourlyWeather] = []
        if forecast_list and isinstance(forecast_list[0], dict):
            today_hours = forecast_list[0].get("hours", [])
            if isinstance(today_hours, list):
                for h_item in today_hours:
                    if not isinstance(h_item, dict):
                        continue
                    hour_num = int(h_item.get("hour", 0))
                    if hour_num % 3 == 0:
                        temp = int(h_item.get("temperature", 0))
                        precip = int(h_item.get("precipitation", 0))
                        cond = int(h_item.get("condition", 0))
                        ptype = condition_to_text(cond, precip)
                        hour_str = f"{hour_num:02d}:00"
                        hourly_results.append(
                            HourlyWeather(
                                hour=hour_str,
                                temperature=temp,
                                precipitation=precip,
                                condition_desc=ptype,
                            )
                        )

        _weather_cache = (now, days_results, hourly_results)
        return days_results, hourly_results
    except Exception:
        return [], []


def format_weather_text(weather_days: List[DayWeather], hourly_list: List[HourlyWeather]) -> str:
    if not weather_days:
        return "🌤️ *Прогноз погоди (Міжгір'я):* ⚠️ Не вдалося отримати прогноз"
    
    lines = ["🌤️ *Прогноз погоди (Міжгір'я):*"]
    
    if hourly_list:
        lines.append("\n⏰ *Погодинно (на сьогодні):*")
        for h in hourly_list:
            t_sign = "+" if h.temperature > 0 else ""
            lines.append(f"• {h.hour}: {t_sign}{h.temperature}°C, 🌧️ опади: {h.precipitation}% ({h.condition_desc})")

    lines.append("\n📅 *На 3 дні:*")
    for day in weather_days:
        t_sign_min = "+" if day.temp_min > 0 else ""
        t_sign_max = "+" if day.temp_max > 0 else ""
        lines.append(
            f"• {day.date}: {t_sign_min}{day.temp_min}°C … {t_sign_max}{day.temp_max}°C | 🌧️ опади: {day.precipitation}% ({day.precip_type})"
        )
        
    return "\n".join(lines)
