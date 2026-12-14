# meteorshowercalendar
Visualization of annual meteor showers by solar longitude and peak hourly rate.

The calendar is a circle representing Earth's orbit. Each shower is placed at the solar longitude of its peak, so its
position is the same every year, with January 1 at the top and the year running clockwise. Bars point outward from the
orbit, and bars and labels are coloured by the AMS shower class:

* **gold**: major showers (Class I)
* **green**: minor showers (Class II)
* **grey**: weak showers (Class IV)
* **dashed blue**: variable showers (Class III), which are usually quiet but occasionally produce outbursts. They have
  no typical rate, so the dashed line runs up to the strongest outburst rate seen (capped), topped by an open circle

For annual showers, bar length is the peak number of meteors per hour under ideal dark skies.

The radial scale is logarithmic so that weak showers remain visible next to the Perseids and Geminids.

## Labeled Diagram

Every shower is labeled with its name and 2027 peak date (UTC). Larger, bolder labels are stronger
showers, and variable showers are in italics.

![meteor shower calendar](meteor_shower_circular_calendar_labeled.png "Meteor Shower Calendar")

An unlabeled version is in [meteor_shower_circular_calendar.png](meteor_shower_circular_calendar.png).

## Getting the data

The shower data is not included in this repository. It comes from the American Meteor Society's
[annual meteor shower list](https://www.amsmeteors.org/meteor-showers/2020-meteor-shower-list/), which is published
only as web page tables. The AMS gives variable showers' rates only as "var", so their outburst rates come from
Stellarium's [MeteorShowers plugin data](https://github.com/Stellarium/stellarium/blob/c266ab5e0d75503ff05d7767820a1d570ab20581/plugins/MeteorShowers/resources/MeteorShowers.json).

`ams_showers.py` downloads the AMS page to `ams_meteor_shower_list.html` and the Stellarium data to
`MeteorShowers.json`, then combines them into `ams_showers.csv`:

```
uv run --with-requirements requirements.txt python ams_showers.py
```

The chart does this automatically the first time it runs. If a download fails, save the page from a browser under
the same file name in this directory and run the command above. To pick up a newer AMS list, delete
`ams_meteor_shower_list.html` and `ams_showers.csv` and run it again.

All three files are git-ignored.

## Usage

```
uv run --with-requirements requirements.txt python -m unittest meteor_shower_circular_calendar
```

This draws both charts, `meteor_shower_circular_calendar.png` and `meteor_shower_circular_calendar_labeled.png`.
Peak dates are computed for the year set by `YEAR` in `meteor_shower_circular_calendar.py` from each shower's solar
longitude.

The chart loads the JPL DE421 ephemeris (`de421.bsp`) from `/var/data`, downloading it there if needed.

`meteor_calendar_table.py` (tested by `tests.py`) builds a separate table from the Stellarium MeteorShowers plugin
data; the chart does not use it.

## Data sources

* meteor shower data including solar longitude, peak hourly rate and class:
  [American Meteor Society](https://www.amsmeteors.org/meteor-showers/2020-meteor-shower-list/) (original source:
  International Meteor Organization and Masahiro Koseki)
* variable shower outburst rates: [Stellarium](https://github.com/Stellarium/stellarium) MeteorShowers plugin
* Sun positions: JPL DE421 ephemeris via [Skyfield](https://rhodesmill.org/skyfield/)
