# ============================================================
#  🌤️  Weather Forecast – Google Colab
#  Uses Open-Meteo (https://open-meteo.com/)
#  ✅ Completely FREE  |  ✅ No API key required
# ============================================================

# ---------- Install dependencies (Colab-friendly) -----------
import subprocess, sys
subprocess.check_call([sys.executable, "-m", "pip", "install", "-q",
                       "openmeteo-requests", "requests-cache", "retry-requests",
                       "pandas", "matplotlib", "ipywidgets"])

# ---------- Imports -----------------------------------------
import openmeteo_requests
import requests_cache
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from retry_requests import retry
from datetime import datetime, timedelta
import ipywidgets as widgets
from IPython.display import display, clear_output

# ============================================================
#  CONFIGURATION  – change city / coordinates here if needed
# ============================================================
CITIES = {
    "Helsinki"    : (60.1699,  24.9384),
    "London"      : (51.5074,  -0.1278),
    "New York"    : (40.7128, -74.0060),
    "Tokyo"       : (35.6895, 139.6917),
    "Sydney"      : (-33.8688, 151.2093),
    "São Paulo"   : (-23.5505, -46.6333),
    "Dubai"       : (25.2048,  55.2708),
    "Cape Town"   : (-33.9249,  18.4241),
}

WMO_DESCRIPTIONS = {
    0: "☀️ Clear sky", 1: "🌤️ Mainly clear", 2: "⛅ Partly cloudy",
    3: "☁️ Overcast", 45: "🌫️ Foggy", 48: "🌫️ Icy fog",
    51: "🌦️ Light drizzle", 53: "🌦️ Moderate drizzle", 55: "🌧️ Dense drizzle",
    61: "🌧️ Slight rain", 63: "🌧️ Moderate rain", 65: "🌧️ Heavy rain",
    71: "🌨️ Slight snow", 73: "🌨️ Moderate snow", 75: "❄️ Heavy snow",
    77: "🌨️ Snow grains", 80: "🌦️ Slight showers", 81: "🌧️ Moderate showers",
    82: "⛈️ Violent showers", 85: "🌨️ Snow showers", 86: "❄️ Heavy snow showers",
    95: "⛈️ Thunderstorm", 96: "⛈️ Thunderstorm + hail", 99: "⛈️ Heavy thunderstorm",
}

# ============================================================
#  API CLIENT SETUP
# ============================================================
cache_session = requests_cache.CachedSession('.weather_cache', expire_after=3600)
retry_session = retry(cache_session, retries=5, backoff_factor=0.2)
om = openmeteo_requests.Client(session=retry_session)

# ============================================================
#  FETCH WEATHER
# ============================================================
def fetch_weather(city: str) -> dict:
    lat, lon = CITIES[city]
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": [
            "temperature_2m", "apparent_temperature",
            "precipitation_probability", "precipitation",
            "windspeed_10m", "relativehumidity_2m",
            "weathercode",
        ],
        "daily": [
            "weathercode", "temperature_2m_max", "temperature_2m_min",
            "precipitation_sum", "windspeed_10m_max",
            "sunrise", "sunset",
        ],
        "current": [
            "temperature_2m", "windspeed_10m",
            "weathercode", "is_day",
        ],
        "timezone": "auto",
        "forecast_days": 7,
    }
    responses = om.weather_api("https://api.open-meteo.com/v1/forecast", params=params)
    r = responses[0]

    # ---- Hourly DataFrame ----
    h = r.Hourly()
    times = pd.date_range(
        start=pd.Timestamp(h.Time(), unit="s", tz="UTC"),
        end=pd.Timestamp(h.TimeEnd(), unit="s", tz="UTC"),
        freq=pd.Timedelta(seconds=h.Interval()),
        inclusive="left"
    )
    hourly = pd.DataFrame({
        "time": times,
        "temperature":        h.Variables(0).ValuesAsNumpy(),
        "apparent_temp":      h.Variables(1).ValuesAsNumpy(),
        "precip_prob":        h.Variables(2).ValuesAsNumpy(),
        "precipitation":      h.Variables(3).ValuesAsNumpy(),
        "windspeed":          h.Variables(4).ValuesAsNumpy(),
        "humidity":           h.Variables(5).ValuesAsNumpy(),
        "weathercode":        h.Variables(6).ValuesAsNumpy(),
    })

    # ---- Daily DataFrame ----
    d = r.Daily()
    days = pd.date_range(
        start=pd.Timestamp(d.Time(), unit="s", tz="UTC"),
        periods=d.Variables(0).ValuesAsNumpy().size,
        freq="D"
    )
    daily = pd.DataFrame({
        "date": days,
        "weathercode":  d.Variables(0).ValuesAsNumpy(),
        "temp_max":     d.Variables(1).ValuesAsNumpy(),
        "temp_min":     d.Variables(2).ValuesAsNumpy(),
        "precip_sum":   d.Variables(3).ValuesAsNumpy(),
        "wind_max":     d.Variables(4).ValuesAsNumpy(),
        "sunrise":      d.Variables(5).ValuesAsNumpy(),
        "sunset":       d.Variables(6).ValuesAsNumpy(),
    })

    c = r.Current()
    return {
        "city": city, "lat": lat, "lon": lon,
        "timezone": r.Timezone(),
        "hourly": hourly, "daily": daily,
        "current_temp":   float(c.Variables(0).Value()),
        "current_wind":   float(c.Variables(1).Value()),
        "current_code":   int(c.Variables(2).Value()),
        "current_is_day": int(c.Variables(3).Value()),
    }

# ============================================================
#  PRINT CURRENT CONDITIONS
# ============================================================
def print_current(data: dict):
    code = data["current_code"]
    desc = WMO_DESCRIPTIONS.get(code, "🌡️ Unknown")
    day_night = "☀️ Day" if data["current_is_day"] else "🌙 Night"
    print("=" * 55)
    print(f"  📍 {data['city']}  ({data['lat']:.2f}°, {data['lon']:.2f}°)")
    print(f"  🕐 {datetime.now().strftime('%A, %d %B %Y  %H:%M')}  |  {day_night}")
    print(f"  🌡️  Temperature : {data['current_temp']:.1f} °C")
    print(f"  💨  Wind speed  : {data['current_wind']:.1f} km/h")
    print(f"  🌥️  Condition   : {desc}")
    print(f"  🌐  Timezone    : {data['timezone'].decode()}")
    print("=" * 55)

# ============================================================
#  PRINT 7-DAY SUMMARY
# ============================================================
def print_daily_summary(data: dict):
    print("\n📅  7-Day Forecast\n" + "-" * 55)
    for _, row in data["daily"].iterrows():
        d    = row["date"].strftime("%a %d %b")
        desc = WMO_DESCRIPTIONS.get(int(row["weathercode"]), "❓")
        sr   = datetime.utcfromtimestamp(row["sunrise"]).strftime("%H:%M")
        ss   = datetime.utcfromtimestamp(row["sunset"]).strftime("%H:%M")
        print(f"  {d}  |  {desc:<28}  "
              f"🌡 {row['temp_min']:.0f}–{row['temp_max']:.0f}°C  "
              f"🌧 {row['precip_sum']:.1f}mm  "
              f"💨 {row['wind_max']:.0f}km/h  "
              f"🌅{sr} 🌇{ss}")
    print("-" * 55)

# ============================================================
#  PLOT DASHBOARD
# ============================================================
def plot_dashboard(data: dict):
    hourly = data["hourly"].copy()
    daily  = data["daily"].copy()

    # Show only next 48 h for hourly plots
    now    = pd.Timestamp.now(tz="UTC")
    h48    = hourly[hourly["time"] <= now + pd.Timedelta(hours=48)].copy()

    fig, axes = plt.subplots(3, 2, figsize=(15, 12))
    fig.suptitle(f"🌤️  Weather Dashboard — {data['city']}",
                 fontsize=18, fontweight="bold", y=1.01)
    fig.patch.set_facecolor("#f0f4f8")
    for ax in axes.flat:
        ax.set_facecolor("#ffffff")
        ax.spines[["top","right"]].set_visible(False)

    fmt = mdates.DateFormatter("%a %Hh")

    # 1 – Temperature (hourly)
    ax = axes[0, 0]
    ax.plot(h48["time"], h48["temperature"],      color="#e74c3c", lw=2, label="Actual")
    ax.plot(h48["time"], h48["apparent_temp"],     color="#e74c3c", lw=1.5,
            linestyle="--", alpha=0.7, label="Feels like")
    ax.fill_between(h48["time"], h48["temperature"], alpha=0.1, color="#e74c3c")
    ax.set_title("🌡️ Temperature (48 h)", fontweight="bold")
    ax.set_ylabel("°C"); ax.legend(); ax.xaxis.set_major_formatter(fmt)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30)

    # 2 – Precipitation probability (hourly)
    ax = axes[0, 1]
    ax.bar(h48["time"], h48["precip_prob"], color="#3498db",
           width=0.03, alpha=0.8, label="Prob %")
    ax.set_title("🌧️ Precipitation Probability (48 h)", fontweight="bold")
    ax.set_ylabel("%"); ax.set_ylim(0, 100); ax.xaxis.set_major_formatter(fmt)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30)

    # 3 – Wind speed (hourly)
    ax = axes[1, 0]
    ax.plot(h48["time"], h48["windspeed"], color="#27ae60", lw=2)
    ax.fill_between(h48["time"], h48["windspeed"], alpha=0.15, color="#27ae60")
    ax.set_title("💨 Wind Speed (48 h)", fontweight="bold")
    ax.set_ylabel("km/h"); ax.xaxis.set_major_formatter(fmt)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30)

    # 4 – Humidity (hourly)
    ax = axes[1, 1]
    ax.plot(h48["time"], h48["humidity"], color="#8e44ad", lw=2)
    ax.fill_between(h48["time"], h48["humidity"], alpha=0.15, color="#8e44ad")
    ax.set_title("💧 Relative Humidity (48 h)", fontweight="bold")
    ax.set_ylabel("%"); ax.set_ylim(0, 100); ax.xaxis.set_major_formatter(fmt)
    plt.setp(ax.xaxis.get_majorticklabels(), rotation=30)

    # 5 – Daily min/max temperatures
    ax = axes[2, 0]
    x = range(len(daily))
    labels = [d.strftime("%a %d") for d in daily["date"]]
    ax.fill_between(x, daily["temp_min"], daily["temp_max"],
                    alpha=0.3, color="#e67e22")
    ax.plot(x, daily["temp_max"], "o-", color="#c0392b", lw=2, label="Max")
    ax.plot(x, daily["temp_min"], "o-", color="#2980b9", lw=2, label="Min")
    ax.set_title("📅 Daily Temperature Range (7 days)", fontweight="bold")
    ax.set_ylabel("°C"); ax.set_xticks(list(x)); ax.set_xticklabels(labels, rotation=30)
    ax.legend()

    # 6 – Daily precipitation sum
    ax = axes[2, 1]
    colors = ["#3498db" if p < 5 else "#1a5276" for p in daily["precip_sum"]]
    ax.bar(labels, daily["precip_sum"], color=colors, alpha=0.85)
    ax.set_title("🌂 Daily Precipitation (7 days)", fontweight="bold")
    ax.set_ylabel("mm"); plt.setp(ax.xaxis.get_majorticklabels(), rotation=30)

    plt.tight_layout()
    plt.savefig("weather_dashboard.png", dpi=150, bbox_inches="tight")
    plt.show()
    print("✅  Chart saved to weather_dashboard.png")

# ============================================================
#  INTERACTIVE WIDGET  (Colab ipywidgets)
# ============================================================
def run_app():
    city_dropdown = widgets.Dropdown(
        options=list(CITIES.keys()),
        value="Helsinki",
        description="📍 City:",
        style={"description_width": "initial"},
        layout=widgets.Layout(width="300px")
    )
    run_btn = widgets.Button(
        description="🔍 Get Forecast",
        button_style="primary",
        layout=widgets.Layout(width="160px", height="35px")
    )
    out = widgets.Output()

    def on_click(_):
        with out:
            clear_output(wait=True)
            print(f"⏳ Fetching weather for {city_dropdown.value} …")
            try:
                data = fetch_weather(city_dropdown.value)
                clear_output(wait=True)
                print_current(data)
                print_daily_summary(data)
                plot_dashboard(data)
            except Exception as e:
                print(f"❌ Error: {e}")

    run_btn.on_click(on_click)
    display(widgets.HBox([city_dropdown, run_btn]), out)

# ============================================================
#  ENTRY POINT
# ============================================================
print("🌍  Weather Forecast App  |  Powered by Open-Meteo (free, no API key)")
print("=" * 55)
run_app()
