import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional


@dataclass(frozen=True)
class DayWeather:
    date: str
    temp_min: int
    temp_max: int
    summary: str
    wind_speed: float
    precipitation: int


def fetch_mizhhiria_weather() -> List[DayWeather]:
    # Using today's date for sinoptik URL or default route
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
            return []
        start_idx += len(marker)
        
        end_idx = html.find("</script>", start_idx)
        if end_idx == -1:
            return []
            
        json_str = html[start_idx:end_idx].strip()
        if json_str.endswith("."):
            json_str = json_str[:-1]
            
        data = json.loads(json_str)
        forecast_list = data.get("weather", {}).get("data", {}).get("forecast", [])
        if not isinstance(forecast_list, list):
            return []
            
        results: List[DayWeather] = []
        for item in forecast_list[:3]:  # Today + 2 days
            if not isinstance(item, dict):
                continue
            date_val = str(item.get("date", ""))
            temp_dict = item.get("temperature", {})
            t_min = int(temp_dict.get("min", 0))
            t_max = int(temp_dict.get("max", 0))
            verbal = item.get("verbal", {})
            summary = str(verbal.get("generic", "Без описів"))
            
            # extract wind and precipitation from first hour or average
            hours = item.get("hours", [])
            wind = 0.0
            precip = 0
            if hours and isinstance(hours, list) and isinstance(hours[0], dict):
                h0 = hours[0]
                wind_dict = h0.get("wind", {})
                wind = float(wind_dict.get("speed", 0.0))
                precip = int(h0.get("precipitation", 0))
                
            results.append(
                DayWeather(
                    date=date_val,
                    temp_min=t_min,
                    temp_max=t_max,
                    summary=summary,
                    wind_speed=wind,
                    precipitation=precip,
                )
            )
        return results
    except Exception:
        return []


def format_weather_text(weather_days: List[DayWeather]) -> str:
    if not weather_days:
        return "🌤️ Погода у Міжгір'ї: ⚠️ Не вдалося отримати прогноз"
    
    lines = ["🌤️ **Прогноз погоди (Міжгір'я):**"]
    for day in weather_days:
        t_sign_min = "+" if day.temp_min > 0 else ""
        t_sign_max = "+" if day.temp_max > 0 else ""
        lines.append(
            f"📅 `{day.date}`: {t_sign_min}{day.temp_min}°C … {t_sign_max}{day.temp_max}°C, вітер {day.wind_speed} м/с"
        )
    return "\n".join(lines)
