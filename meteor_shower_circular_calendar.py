import calendar
import math
import os
import unittest
from datetime import datetime

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytz
from matplotlib.lines import Line2D
from skyfield.api import Loader
from skyfield.framelib import ecliptic_frame

import ams_showers

# move Y 0 out from center to better represent Earth's orbital path
INNER_RADIUS = 20
# variable showers are drawn up to the highest rate seen, capped so storms don't dominate the chart
ZHR_CAP = 200
# variable showers have no typical rate, so their labels are sized as if their ZHR were this
VARIABLE_ZHR = 20
# ring the shower labels start on, beyond the tallest bar
LABEL_RADIUS = INNER_RADIUS + ZHR_CAP + 40

YEAR = 2027
DISPLAY_TZ = 'UTC'

GREY82 = "#d1d1d1"
GREY60 = "#999999"

# AMS shower classes: bar colour, label colour (a darker step of the same hue, >= 5:1 on white), legend text.
# Gold/green/blue pass colorblind separation as a set; weak showers are neutral grey.
CLASS_STYLES = {
    'major': dict(bar='#f2a600', text='#8a6100', legend='Major showers (Class I)'),
    'minor': dict(bar='#008a17', text='#007a14', legend='Minor showers (Class II)'),
    'weak': dict(bar='#9e9e9e', text='#6b6b6b', legend='Weak showers (Class IV)'),
    'variable': dict(bar='#257de0', text='#1d5fb4',
                     legend='Variable showers (Class III)\nusually quiet; dashed up to the strongest outbursts seen'),
}

TITLE = "Annual Meteor Showers"

DATA_CREDIT = ("Shower data: American Meteor Society annual meteor shower list, "
               "courtesy of the International Meteor Organization and Masahiro Koseki\n"
               "Variable shower outburst rates: Stellarium MeteorShowers plugin\n"
               f"Sun/Earth positions: JPL DE421 ephemeris  •  Peak dates for {YEAR}, UTC")

# per-output layout: the labeled chart needs a bigger canvas with margins for the radial labels
STYLES = {
    False: dict(filename="meteor_shower_circular_calendar.png", figsize=(8, 8), margin=None,
                legend_size=6, credit_size=5, title_size=16),
    True: dict(filename="meteor_shower_circular_calendar_labeled.png", figsize=(14, 14), margin=0.2,
               legend_size=10, credit_size=8, title_size=28),
}

load = Loader("/var/data")  # reuse ephemeris across projects
eph = load("de421.bsp")
ts = load.timescale()
earth = eph['earth']
sun = eph['sun']


def solar_longitude(t):
    """Apparent geocentric ecliptic longitude of the Sun (degrees, equinox of date) at skyfield time(s) t."""
    _, lon, _ = earth.at(t).observe(sun).apparent().frame_latlon(ecliptic_frame)
    return lon.degrees


def get_solar_longitude(date_str, timezone_str='UTC'):
    """Solar longitude for a 'YYYY-MM-DD HH:MM:SS' local time string; returns (degrees, aware datetime)."""
    aware_dt = pytz.timezone(timezone_str).localize(datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S'))
    return solar_longitude(ts.from_datetime(aware_dt)), aware_dt


def peak_dates(longitudes, year=YEAR):
    """Time (in DISPLAY_TZ) during the year when the Sun reaches each solar longitude."""
    t = ts.utc(year, 1, 1, range(366 * 24))  # hourly through the year
    lon = np.unwrap(solar_longitude(t), period=360)
    target = np.asarray(longitudes, dtype=float)
    target = np.where(target < lon[0], target + 360, target)
    utc = ts.tt_jd(np.interp(target, lon, t.tt)).utc_datetime()
    return pd.to_datetime(utc, utc=True).tz_convert(DISPLAY_TZ)


def load_showers(csv_filename=ams_showers.AMS_CSV):
    """AMS showers sorted by solar longitude, with each one's peak date, plotted ZHR and bar top.

    The CSV is built from the AMS web page on first use (see ams_showers.py).
    """
    df = pd.read_csv(csv_filename) if os.path.exists(csv_filename) else ams_showers.build_csv(csv_filename)
    df['variable'] = df['class'] == 'variable'
    # only variable showers lack a ZHR; their bars run up to the highest rate seen
    df['plot_zhr'] = df['zhr'].fillna(df['zhr_high'].clip(upper=ZHR_CAP)).fillna(VARIABLE_ZHR)
    df = df.sort_values(['sl_peak', 'name']).reset_index(drop=True)

    df['date_peak'] = peak_dates(df['sl_peak'])
    df['bar_top'] = INNER_RADIUS + df['plot_zhr']
    df['angles_radians'] = np.radians(df['sl_peak'])
    return df


def readable_rotation(screen_deg):
    """Text rotation for a direction on screen, flipped on the left half so it never reads upside down.

    Returns (rotation, flipped).
    """
    screen_deg %= 360
    if 90 < screen_deg < 270:
        return screen_deg - 180, True
    return screen_deg, False


def main(labeled=True):
    style = STYLES[labeled]
    df = load_showers()
    regular = df[~df['variable']]
    variable = df[df['variable']]

    # theta runs clockwise, so a point at solar longitude L sits at screen angle offset_deg - L.
    # Choose the offset that puts Jan 1 at the top.
    jan_1 = pytz.timezone(DISPLAY_TZ).localize(datetime(YEAR, 1, 1))
    offset_deg = 90 + solar_longitude(ts.from_datetime(jan_1))

    fig, ax = plt.subplots(figsize=style['figsize'], subplot_kw={"projection": "polar"})
    if style['margin']:
        # leave room around the plot for the radial labels, which extend past the axes
        m = style['margin']
        fig.subplots_adjust(left=m, right=1 - m, bottom=m, top=1 - m)
    fig.patch.set_facecolor("white")
    fig.suptitle(TITLE, y=0.97, size=style['title_size'], family="Arial", weight="bold")
    ax.set_facecolor("white")
    ax.set_rscale("symlog")
    ax.set_theta_offset(math.radians(offset_deg))
    ax.set_theta_direction(-1)

    # lines, and round toppers for annual showers, coloured by class
    colors = regular['class'].map(lambda c: CLASS_STYLES[c]['bar'])
    ax.vlines(regular['angles_radians'], INNER_RADIUS, regular['bar_top'], color=colors,
              lw=np.log10(regular['bar_top']) * 2.5)
    ax.scatter(regular['angles_radians'], regular['bar_top'], regular['bar_top'] / 2, color=colors)

    # variable showers: dashed from the orbit up to the highest rate seen, topped with an open circle
    blue = CLASS_STYLES['variable']['bar']
    ax.vlines(variable['angles_radians'], INNER_RADIUS, variable['bar_top'], color=blue, lw=2, linestyles='dashed')
    ax.scatter(variable['angles_radians'], variable['bar_top'], 30, facecolor='white', edgecolor=blue, lw=1.5,
               zorder=3)

    draw_seasons(ax, offset_deg, labeled)
    draw_months(ax, offset_deg)

    # Remove outer spines, grid lines, ticks, and tick labels.
    ax.spines["start"].set_color("none")
    ax.spines["polar"].set_color("none")
    ax.grid(False)
    ax.set_xticks([])
    ax.set_yticklabels([])

    # add a circle for the orbit
    ax.plot(np.linspace(0, 2 * np.pi, 200), np.full(200, INNER_RADIUS), color='k', lw=1.0)

    if labeled:
        ax.set_ylim(0, LABEL_RADIUS)
        label_showers(ax, df, offset_deg)

    add_legend_and_credit(fig, labeled, style)

    fig.savefig(style['filename'], dpi=300)
    plt.close(fig)
    print(f"Saved {style['filename']}")


def draw_seasons(ax, offset_deg, labeled):
    """Equinox and solstice names: outside the orbit on the plain chart, inside the month names when labeled."""
    seasons = [  # label, solar longitude, rotation, ha, va (for the plain chart)
        ('March Equinox', 0, 0, "left", "center"),
        ('June Solstice', 90, 90, "center", "top"),
        ('September Equinox', 180, 0, "right", "center"),
        ('December Solstice', 270, 90, "center", "bottom"),
    ]
    for label, deg, rotation, ha, va in seasons:
        if labeled:
            # shower labels own the outside, so read along the radius, inward from the month names
            rotation, flipped = readable_rotation(offset_deg - deg)
            ax.text(s=label, x=math.radians(deg), y=INNER_RADIUS - 13,
                    ha='left' if flipped else 'right', va='center', rotation=rotation, rotation_mode='anchor',
                    size=8, family="Arial", weight="bold", color=GREY60)
        else:
            ax.text(s=label, x=math.radians(deg), y=INNER_RADIUS + 10,
                    ha=ha, va=va, ma="center", rotation=rotation + offset_deg,
                    size=10, family="Arial", weight="bold", color=GREY82)


def draw_months(ax, offset_deg):
    """Month names inside the orbit at mid-month, tangent to the circle."""
    longitudes = solar_longitude(ts.utc(YEAR, range(1, 13), 15, 12))
    for month, lon in enumerate(longitudes, start=1):
        rotation, _ = readable_rotation(offset_deg - lon + 90)
        ax.text(s=calendar.month_abbr[month], x=math.radians(lon), y=INNER_RADIUS - 10,
                ha='center', va='center', ma="center", rotation=rotation,
                size=10, family="Arial", weight="bold", color=GREY82)


def add_legend_and_credit(fig, labeled, style):
    """Legend in the lower left, small data credit in the lower right."""
    handles = [
        Line2D([0], [0], color=CLASS_STYLES[c]['bar'], lw=4, marker='o', markersize=7,
               label=CLASS_STYLES[c]['legend'])
        for c in ('major', 'minor', 'weak')
    ]
    blue = CLASS_STYLES['variable']['bar']
    handles.append(Line2D([0, 1], [0, 0], color=blue, lw=2, ls='--', marker='o', markersize=6, markerfacecolor='white',
                          markevery=[1], label=CLASS_STYLES['variable']['legend']))
    if labeled:
        handles.append(Line2D([], [], ls='none', label='Larger, bolder labels are stronger showers'))
    font = {'family': 'Arial', 'size': style['legend_size']}
    fig.legend(handles=handles, loc='lower left', bbox_to_anchor=(0.03, 0.03),
               frameon=False, handlelength=2.5, prop=font,
               title='Bar length: peak meteors per hour (ZHR)',
               title_fontproperties={**font, 'weight': 'bold'}, alignment='left')
    fig.text(0.97, 0.03, DATA_CREDIT, ha='right', va='bottom',
             size=style['credit_size'], color='#888888', family="Arial")


def spread_angles(angles, min_gaps, iterations=2000):
    """Nudge sorted angles (degrees) apart until neighbours are at least min_gaps apart, wrapping at 360."""
    pos = [float(a) for a in angles]
    gaps = [float(g) for g in min_gaps]
    n = len(pos)
    for _ in range(iterations):
        moved = False
        for i in range(n):
            j = (i + 1) % n
            # signed gap (kept unwrapped so a pair that crosses still reads as too close, not ~360 apart)
            gap = pos[j] - pos[i] + (360 if j == 0 else 0)
            need = (gaps[i] + gaps[j]) / 2
            if gap < need - 1e-6:
                push = (need - gap) / 4
                pos[i] -= push
                pos[j] += push
                moved = True
        if not moved:
            break
    return np.array(pos) % 360


def label_showers(ax, df, offset_deg):
    """Label every shower on a ring outside the bars, with font size scaled by ZHR.

    Labels take their shower class's colour; variable showers are in italics.
    Labels in crowded stretches are nudged apart and joined to their bar by a thin leader line.
    """
    # ~6pt for the faintest showers up to ~13pt for the strongest
    sizes = 5 + 3.5 * np.log10(np.maximum(df['zhr'].fillna(VARIABLE_ZHR), 1) + 1)
    # roughly one line height of angular space per label at the label ring
    label_angles = spread_angles(df['sl_peak'], sizes * 0.32)

    for row, shower_class, size, label_deg in zip(df.itertuples(), df['class'], sizes, label_angles):
        # leader line: from just past the bar tip out to the ring, bending over to the label's angle
        ax.plot([row.angles_radians, row.angles_radians, math.radians(label_deg)],
                [row.bar_top * 1.05, LABEL_RADIUS * 0.85, LABEL_RADIUS * 0.97],
                color='#bbbbbb', lw=0.4, zorder=0)

        rotation, flipped = readable_rotation(offset_deg - label_deg)
        dt = row.date_peak
        ax.text(
            s=f"{row.label}  {dt:%b} {dt.day}",
            x=math.radians(label_deg), y=LABEL_RADIUS,
            ha='right' if flipped else 'left', va='center', rotation=rotation, rotation_mode='anchor',
            size=size, family="Arial", weight="bold" if row.zhr >= 20 else "normal",
            color=CLASS_STYLES[shower_class]['text'], style='italic' if row.variable else 'normal',
        )


class MyTestCase(unittest.TestCase):
    def test_something(self):
        main(labeled=False)
        main(labeled=True)

    def test_date_to_sl(self):
        date_str = '2025-01-01 01:00:00'
        timezone_str = 'US/Eastern'
        solar_longitude, dt = get_solar_longitude(date_str, timezone_str)
        print(f"Solar Longitude on {date_str} ({timezone_str}): {solar_longitude:.6f} degrees")

    def test_parse_ams_solar_longitude(self):
        for text, expected in [('283.25°', 283.25), ('033°.6', 33.6), ('319°4', 319.4), ('270°65', 270.65),
                               ('255°', 255.0)]:
            self.assertAlmostEqual(ams_showers.parse_solar_longitude(text), expected)

    def test_peak_dates(self):
        # within a day of the AMS 2026 list's maximum dates, which name the night/morning of the peak
        perseids, geminids = peak_dates([140.5, 261.85], year=2026).tz_convert('UTC')
        self.assertLess(abs(perseids - pd.Timestamp('2026-08-13', tz='UTC')), pd.Timedelta(days=1))
        self.assertLess(abs(geminids - pd.Timestamp('2026-12-14', tz='UTC')), pd.Timedelta(days=1))

    def test_march_equinox_is_zero(self):
        lon, _ = get_solar_longitude('2025-03-20 09:01:00')
        self.assertAlmostEqual((lon + 180) % 360 - 180, 0, delta=0.01)


if __name__ == "__main__":
    unittest.main()
