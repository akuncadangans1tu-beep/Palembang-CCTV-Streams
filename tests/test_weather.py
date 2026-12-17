import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import weather


class WeatherTests(unittest.TestCase):
    def test_main_handles_open_meteo_array_payloads(self):
        today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")
        forecast = {
            "current": {
                "temperature_2m": 31.2,
                "relative_humidity_2m": 78,
                "apparent_temperature": 36.0,
                "precipitation": 0.2,
                "weather_code": 61,
                "cloud_cover": 65,
                "pressure_msl": 1008,
                "wind_speed_10m": 8,
                "wind_gusts_10m": 18,
                "is_day": 1,
            },
            "hourly": {
                "time": [today + "T10:00", today + "T11:00", today + "T12:00"],
                "temperature_2m": [30.0, 31.0, 32.0],
                "precipitation_probability": [40, 50, 60],
                "precipitation": [0.2, 0.1, 0.0],
                "weather_code": [61, 61],
                "visibility": [6000, 7000, 8000],
            },
            "daily": {
                "time": [today],
                "temperature_2m_max": [33.0],
                "temperature_2m_min": [25.0],
                "precipitation_sum": [2.0],
                "precipitation_probability_max": [70],
                "weather_code": [61],
                "sunrise": [today + "T06:00"],
                "sunset": [today + "T18:00"],
                "uv_index_max": [8.0],
            },
        }
        air_quality = {
            "current": {
                "us_aqi": 55,
                "pm2_5": 8.0,
                "pm10": 10.0,
                "dust": 1.0,
                "uv_index": 7.0,
            }
        }

        def fake_get(url, default=None):
            if "api.open-meteo.com/v1/forecast" in url:
                return forecast
            if "air-quality-api.open-meteo.com" in url:
                return air_quality
            if "archive-api.open-meteo.com" in url:
                return {"daily": {"temperature_2m_mean": [26.0]}}
            return default

        original_cwd = Path.cwd()
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                workdir = Path(temp_dir)
                data_dir = workdir / "data"
                data_dir.mkdir()
                os.chdir(workdir)
                with patch.object(weather, "D", data_dir), patch.object(weather, "get", side_effect=fake_get):
                    weather.main()
                result = json.loads((data_dir / "weather.json").read_text(encoding="utf-8"))
        finally:
            os.chdir(original_cwd)

        self.assertEqual([h["temp"] for h in result["hourly"]], [30.0, 31.0, 32.0])
        self.assertEqual(result["hourly"][2]["code"], 0)
        self.assertEqual(result["daily"][0]["tmax"], 33.0)


if __name__ == "__main__":
    unittest.main()
