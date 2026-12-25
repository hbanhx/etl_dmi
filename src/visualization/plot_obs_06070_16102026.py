from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import psycopg
from psycopg.rows import dict_row

from database.connection import connection_string


STATION_ID = "06070"
PARAMETER_ID = "temp_dry"
START_DATE = date(2026, 10, 16)
END_DATE = date(2026, 10, 16)

TIME_ZONE = ZoneInfo("Europe/Copenhagen")
UTC = ZoneInfo("UTC")


def format_date(day: date) -> str:
    months = (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )

    return f"{day.day} {months[day.month - 1]} {day.year}"


def main():

    # Date 16. october 2026:
    # DK start:     16. october at 00:00AM (UTC+2)
    # UTC start:    15. october at 22:00PM
    #
    # DK end:       17. october at 00:00PM (UTC+2)
    # UTC-end:      16. october at 22:00PM

    local_start = datetime.combine(
        START_DATE,
        time.min,
        tzinfo=TIME_ZONE,
    )

    local_end = datetime.combine(
        END_DATE + timedelta(days=1),
        time.min,
        tzinfo=TIME_ZONE,
    )

    data_end = local_end + timedelta(hours=1)

    # Database UTC.
    utc_start = local_start.astimezone(UTC)
    utc_end = data_end.astimezone(UTC)

    with psycopg.connect(connection_string(), row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    s.station_id,
                    s.name,
                    o.observed,
                    o.value
                FROM dmi.observations AS o
                LEFT JOIN dmi.stations AS s
                    ON s.station_id = o.station_id
                WHERE o.station_id = %s
                AND o.parameter_id = %s
                AND o.observed >= %s
                AND o.observed < %s
                ORDER BY o.observed
                """,
                (
                    STATION_ID,
                    PARAMETER_ID,
                    utc_start,
                    utc_end,
                ),
            )

            rows = cur.fetchall()

    if not rows:
        print(
            f"No observations found."
        )
        return

    df = pd.DataFrame(rows)

    # COnvert from UTC
    df["observed"] = pd.to_datetime(
        df["observed"],
        errors="coerce",
        utc=True,
    )

    # Convert timezone
    df["observed"] = df["observed"].dt.tz_convert(TIME_ZONE)

    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    df = (
        df.dropna(subset=["observed", "value"])
        .set_index("observed")
        .sort_index()
    )

    # Resampling after localization
    hourly = (
        df["value"]
        .resample("1h")
        .agg(
            minimum="min",
            maximum="max",
            mean="mean",
        )
        .dropna(how="all")
    )

    # First resampling, then convert timezone
    hourly.index = hourly.index.tz_localize(None)


    # Create figure
    fig = go.Figure()

    series = (
        ("Minimum", "minimum", "#55B5DF"),
        ("Maximum", "maximum", "#ED8585"),
        ("Mean", "mean", "#83DCD7"),
    )

    for label, column, color in series:
        fig.add_trace(
            go.Scatter(
                x=hourly.index,
                y=hourly[column],
                name=label,
                mode="lines+markers",
                line=dict(
                    color=color,
                    width=2,
                ),
                marker=dict(
                    size=7,
                    color="white",
                    line=dict(
                        color=color,
                        width=2,
                    ),
                ),
                connectgaps=False,
            )
        )

    plot_start = local_start.replace(tzinfo=None)
    plot_end = local_end.replace(tzinfo=None)

    # Tickmarks
    ticks = pd.date_range(
        start=plot_start,
        end=plot_end,
        freq="4h",
    )

    ticktext = [
        tick.strftime("%d/%m %H:%M")
        for tick in ticks
    ]

    fig.update_xaxes(
        # title_text="Time",
        title_standoff=15,
        ticklabelstandoff=10,
        range=[plot_start, plot_end],
        tickmode="array",
        tickvals=ticks,
        ticktext=ticktext,
        showgrid=False,
    )

    fig.update_yaxes(
        title_text="Temperature (°C)",
        title_standoff=15,
        ticklabelstandoff=10,
        range=[0, 25],
        gridcolor="#EAEAEA",
        zeroline=False,
    )

    station_name = rows[0].get("name") or STATION_ID
    station_id = rows[0].get("station_id") or STATION_ID

    
    if START_DATE == END_DATE:
        selected_period = format_date(START_DATE)
    else:
        selected_period = f"{format_date(START_DATE)} – {format_date(END_DATE)}"

    fig.update_layout(
        title=(
            f"{station_name} ({station_id}) – {selected_period}"
            "<br>Temperature (°C)"
        ),
        template="plotly_white",
        height=600,
        margin=dict(
            l=55,
            r=25,
            t=80,
            b=70,
        ),
        legend=dict(
            orientation="h",
            x=0.5,
            xanchor="center",
            y=-0.25,
        ),
    )

    fig.show()


if __name__ == "__main__":
    main()