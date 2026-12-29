"""Compare ventilation strategies over the same day: print a table, draw three charts in ../docs/img.

Each chart exists twice, for GitHub's dark and light pages. In a chart, 1 unit is 1/1200 of its width.
"""
from pathlib import Path

import matplotlib
matplotlib.use("svg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.transforms import IdentityTransform

from booth import (CLOSE, DAY, DT, MAX_FLOW, OPEN, SENSOR_FAILURE, CoreStrategy, always_full,
                   presence_only, simulate)

FAN_POWER = 0.5 * MAX_FLOW  # W at full speed: 0.5 W for each L/s, see README.md
CHARTS = Path(__file__).parents[1] / "docs" / "img"
THEMES = {  # "signal" is the line to look at, "second" what it is compared with
    "dark": dict(bg="#0B0D0E", line="#262B2D", ink="#ECEAE4", muted="#8A9294",
                 signal="#FF6A3D", second="#7FB2C4"),
    "light": dict(bg="#F6F4EE", line="#D9D5CA", ink="#15181A", muted="#666D70",
                  signal="#D9480F", second="#2F6F86"),
}


def measure(trace):
    occupied = [co2 for people, co2, fan in trace if people]
    return {
        "peak": max(occupied),
        "mean": sum(occupied) / len(occupied),
        "hours": sum(fan > 0 for _, _, fan in trace) * DT / 3600,
        "energy": sum(FAN_POWER * fan ** 3 for _, _, fan in trace) * DT / 3600,  # fan law: cube
    }


def show(name, m):
    print(f"{name:32} {m['peak']:7.0f} {m['mean']:7.0f} {m['hours']:7.1f} {m['energy']:7.1f}")


def clock_axis(ax, start, end, every):
    ticks = range(start, end + 1, every)
    ax.set_xlim(start, end)
    ax.set_xticks(ticks, [f"{t // 3600}:{t % 3600 // 60:02}" for t in ticks])


def new_figure(c, height, title, subtitle, *grid, **options):
    fig, axes = plt.subplots(*grid, figsize=(1200 / 72, height / 72), dpi=72, **options)
    fig.add_artist(FancyBboxPatch((0, 0), 1200, height, boxstyle="round,pad=0,rounding_size=16",
                                  transform=IdentityTransform(), facecolor=c["bg"], linewidth=0, zorder=-1))
    fig.text(48 / 1200, 1 - 62 / height, title, fontsize=28, color=c["ink"])
    fig.text(48 / 1200, 1 - 98 / height, subtitle, fontsize=20, color=c["muted"])
    return fig, axes


def draw_line(ax, trace, column, color, scale=1):
    points = range(0, len(trace), 200)  # one point every 20 s
    ax.plot([OPEN + i * DT for i in points], [trace[i][column] * scale for i in points],
            color=color, linewidth=3)


def mark_peak(ax, c, trace, color, name, offset, align="left"):
    """A dot on the highest CO2 with somebody inside, and its value."""
    step = max((i for i, point in enumerate(trace) if point[0]), key=lambda i: trace[i][1])
    ax.plot(OPEN + step * DT, trace[step][1], "o", color=color, markersize=13,
            markeredgecolor=c["bg"], markeredgewidth=2, zorder=5)
    ax.annotate(f"{name}{trace[step][1]:.0f} ppm", (OPEN + step * DT, trace[step][1]), offset,
                textcoords="offset points", color=c["ink"], ha=align, fontsize=22)


def key(fig, c, height, x, color, name):
    """One legend entry: a short line and its name, below the title."""
    y = 1 - 141 / height
    fig.add_artist(plt.Line2D([x / 1200, (x + 34) / 1200], [y, y], color=color, linewidth=5))
    fig.text((x + 46) / 1200, y, name, color=c["ink"], va="center", fontsize=22)


def save(fig, name, theme, description):
    path = CHARTS / f"{name}-{theme}.svg"
    fig.savefig(path, metadata={"Date": None, "Title": description})
    # For screen readers; and the fonts of the other pictures instead of the one matplotlib measured with.
    drawing = path.read_text(encoding="utf-8").replace("<svg ", '<svg role="img" ', 1).replace('pt"', '"', 2)
    drawing = drawing.replace("'DejaVu Sans Mono'", "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace")
    path.write_text(drawing, encoding="utf-8")
    plt.close(fig)


def draw_day(theme, c, core, fixed):
    height = 660
    fig, (ax, who) = new_figure(c, height, "Same energy, lower peak", "CO2 in the booth over a simulated day, ppm",
                                2, sharex=True, height_ratios=[6, 1])
    fig.subplots_adjust(left=0.075, right=0.96, top=1 - 175 / height, bottom=0.1, hspace=0.2)
    energy = [measure(trace)["energy"] for trace in (core, fixed)]
    key(fig, c, height, 48, c["signal"], f"core/pod.c, {energy[0]:.1f} Wh")
    key(fig, c, height, 440, c["second"], f"fan fixed at 75 % with presence, {energy[1]:.1f} Wh")
    draw_line(ax, fixed, 1, c["second"])
    draw_line(ax, core, 1, c["signal"])
    mark_peak(ax, c, fixed, c["second"], "peak ", (0, 18), "center")
    mark_peak(ax, c, core, c["signal"], "peak ", (-16, -7), "right")
    ax.set_ylim(550, 1350)
    ax.set_yticks([600, 800, 1000, 1200])
    ax.tick_params(labelbottom=False)
    ax.spines["bottom"].set_visible(False)
    for start, end, people in DAY:
        who.bar(start, people, width=end - start, align="edge", color=c["muted"], linewidth=0)
    who.set_yticks([0, 1, 2])
    who.set_title("people inside", fontsize=20, color=c["muted"])
    clock_axis(who, OPEN, CLOSE, 2 * 3600)
    save(fig, "day", theme, "CO2 over a simulated day: the core peaks lower than a fan fixed at 75 % that uses "
                            "the same energy")


def draw_tradeoff(theme, c, full, fixed, core):
    height = 630
    fig, axes = new_figure(c, height, "Against fixed speeds", "each dot is the whole simulated day; lower left is better",
                           1, 2)
    fig.subplots_adjust(left=0.075, right=0.97, top=1 - 215 / height, bottom=0.15, wspace=0.17)
    key(fig, c, height, 48, c["signal"], "core/pod.c")
    key(fig, c, height, 300, c["second"], "fixed speed with presence")
    key(fig, c, height, 750, c["muted"], "always full speed")
    ring = dict(markersize=14, markeredgecolor=c["bg"], markeredgewidth=2)
    for ax, value in zip(axes, ["mean", "peak"]):
        ax.plot([m["energy"] for m in fixed.values()], [m[value] for m in fixed.values()],
                color=c["second"], marker="o", linewidth=3, **ring)
        for speed, m in fixed.items():
            if speed in (40, 60, 80, 100):
                ax.annotate(f"{speed} %", (m["energy"], m[value]), (9, 9), textcoords="offset points", color=c["ink"])
        ax.plot(full["energy"], full[value], "o", color=c["muted"], **ring)
        ax.plot(core["energy"], core[value], "o", color=c["signal"], **{**ring, "markersize": 18})
        ax.set_title(f"{value} CO2 while occupied, ppm", fontsize=20, color=c["muted"])
        ax.set_xlabel("fan energy, Wh (estimated)")
        ax.set_xlim(0, 108)
        ax.margins(y=0.13)
    save(fig, "tradeoff", theme, "CO2 against fan energy: the core has the mean of a 75 % fan and a lower peak")


def draw_failure(theme, c, normal, failed):
    height = 710
    fig, (air, fan) = new_figure(c, height, "Known weak point: the CO2 sensor fails",
                                 "simulated, two people inside until 14:00", 2, sharex=True, height_ratios=[2, 1])
    fig.subplots_adjust(left=0.075, right=0.96, top=1 - 210 / height, bottom=0.09, hspace=0.3)
    key(fig, c, height, 48, c["signal"], "sensor fails from 13:20 to 14:20")
    key(fig, c, height, 600, c["second"], "sensor works")
    for ax, column, scale in [(air, 1, 1), (fan, 2, 100)]:
        ax.axvspan(*SENSOR_FAILURE, color=c["line"], alpha=0.5, linewidth=0, zorder=0)
        draw_line(ax, normal, column, c["second"], scale)
        draw_line(ax, failed, column, c["signal"], scale)
    mark_peak(air, c, failed, c["signal"], "", (14, 4))
    mark_peak(air, c, normal, c["second"], "", (0, 16), "right")
    air.set_title("CO2, ppm", fontsize=20, color=c["muted"])
    air.set_ylim(550, 1550)
    air.set_yticks([600, 900, 1200, 1500])
    air.tick_params(labelbottom=False)
    air.spines["bottom"].set_visible(False)
    fan.set_title("fan, %", fontsize=20, color=c["muted"])
    fan.set_ylim(0, 108)
    fan.set_yticks([0, 60, 100])
    clock_axis(fan, 13 * 3600 - 600, 15 * 3600 - 600, 1200)
    save(fig, "sensor-failure", theme, "Without its sensor the core runs the fan at 60 %, and the CO2 of two people "
                                       "goes higher than with the sensor")


if __name__ == "__main__":
    traces = {
        "always full speed": simulate(always_full),
        "60 % with presence": simulate(presence_only(0.6)),
        "core": simulate(CoreStrategy()),
    }
    failed = simulate(CoreStrategy(), failure=SENSOR_FAILURE)
    same_energy = simulate(presence_only(0.75))
    fixed = {percent: measure(simulate(presence_only(percent / 100)))
             for percent in (40, 50, 60, 70, 75, 80, 90, 100)}

    print(f"{'':32} {'peak':>7} {'mean':>7} {'fan on':>7} {'energy':>7}")
    print(f"{'':32} {'ppm':>7} {'ppm':>7} {'h':>7} {'Wh':>7}")
    for name, trace in traces.items():
        show(name, measure(trace))
    show("core, sensor failed for 1 h", measure(failed))
    print()
    for percent, m in fixed.items():
        show(f"{percent} % with presence", m)

    for theme, c in THEMES.items():
        plt.rcParams.update({
            "svg.hashsalt": "mini-pod", "svg.fonttype": "none",  # the same input gives the same file
            "font.family": "DejaVu Sans Mono", "font.size": 20,  # it comes with matplotlib
            "axes.facecolor": "none", "figure.facecolor": "none", "savefig.facecolor": "none",
            "axes.spines.left": False, "axes.spines.top": False, "axes.spines.right": False,
            "axes.edgecolor": c["line"], "axes.labelcolor": c["muted"], "axes.titlelocation": "left",
            "axes.titlepad": 14, "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
            "grid.color": c["line"], "grid.linewidth": 1.5, "xtick.color": c["muted"], "ytick.color": c["muted"],
            "xtick.major.size": 0, "ytick.major.size": 0, "xtick.major.pad": 18, "ytick.major.pad": 10,
            "lines.solid_joinstyle": "round",
        })
        draw_day(theme, c, traces["core"], same_energy)
        draw_tradeoff(theme, c, measure(traces["always full speed"]), fixed, measure(traces["core"]))
        draw_failure(theme, c, traces["core"], failed)
