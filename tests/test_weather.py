import unittest
from phonebot.weather import DayWeather, format_weather_text


class TestWeather(unittest.TestCase):
    def test_format_weather_empty(self):
        text = format_weather_text([])
        self.assertIn("Не вдалося отримати прогноз", text)

    def test_format_weather_days(self):
        days = [
            DayWeather(date="2027-01-03", temp_min=-2, temp_max=3, summary="Clear", wind_speed=2.5, precipitation=10)
        ]
        text = format_weather_text(days)
        self.assertIn("2027-01-03", text)
        self.assertIn("-2°C", text)
        self.assertIn("+3°C", text)
        self.assertIn("опади: 10%", text)


if __name__ == "__main__":
    unittest.main()
