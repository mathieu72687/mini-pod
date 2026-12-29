"""Draw the two animated pictures of the main README: hero-*.svg and architecture-*.svg.

    python3 docs/img/draw.py        (Python 3 and a C compiler, nothing else)

Nothing in the visit is typed in: core/pod.c runs in the simulator's air model (sensor noise off), and each
frame is built by gateway/fake_pod.py from what the core decided, at the moments firmware/src/main.c sends one.
"""
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path += [str(HERE.parents[1] / "simulator"), str(HERE.parents[1] / "gateway")]

from booth import (DT, LEAK, MAX_FLOW, ROOM_CO2, SENSOR_LAG, SENSOR_PERIOD,  # noqa: E402
                   CoreStrategy, air_step)
from fake_pod import STATES, crc8, status_frame  # noqa: E402

THEMES = {
    "dark": dict(bg="#0B0D0E", panel="#121516", line="#262B2D", ink="#ECEAE4", muted="#8A9294",
                 signal="#FF6A3D", second="#7FB2C4", lamp="#ECEAE4", glow=".17"),
    "light": dict(bg="#F6F4EE", panel="#FFFFFF", line="#D9D5CA", ink="#15181A", muted="#666D70",
                  signal="#D9480F", second="#2F6F86", lamp="#E8B45A", glow=".42"),
}
STYLE = ("text{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:22px;white-space:pre}"
         ".s{font-size:20px}")
STILL = "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"

# "mini-pod" in Archivo Expanded (SIL Open Font License), as an outline: no font to load.
TITLE = (
    "M4.3 0V-32.7H11.7L12.3 -27.1H12.9Q14.6 -29.5 16.8 -30.9Q19.1 -32.2 21.6 -32.8Q24.1 -33.4 26.5 -33.4Q31.1"
    " -33.4 34.1 -31.9Q37.2 -30.4 38.5 -27.1H39.1Q40.9 -29.5 43.1 -30.9Q45.4 -32.2 47.9 -32.8Q50.4 -33.4 52.8"
    " -33.4Q57.2 -33.4 60.2 -32Q63.2 -30.5 64.7 -27.6Q66.2 -24.7 66.2 -20.1V0H57V-18.6Q57 -20.6 56.5 -22.1Q56"
    " -23.5 55 -24.3Q54 -25.2 52.6 -25.6Q51.2 -26 49.5 -26Q47 -26 44.7 -24.9Q42.5 -23.8 41.2 -21.8Q39.8 -19.9"
    " 39.8 -17.3V0H30.7V-18.6Q30.7 -20.6 30.2 -22.1Q29.6 -23.5 28.7 -24.3Q27.7 -25.2 26.3 -25.6Q24.9 -26 23.1"
    " -26Q20.6 -26 18.4 -24.9Q16.1 -23.8 14.8 -21.8Q13.5 -19.9 13.5 -17.3V0ZM74.6 -37.9V-44.9H83.7V-37.9ZM74."
    "6 0V-32.7H83.7V0ZM92.4 0V-32.7H99.7L100.4 -27.1H100.9Q102.7 -29.5 105 -30.9Q107.3 -32.2 109.9 -32.8Q112."
    "5 -33.4 114.9 -33.4Q119.5 -33.4 122.6 -32Q125.7 -30.5 127.3 -27.6Q128.8 -24.7 128.8 -20.1V0H119.7V-18.6Q"
    "119.7 -20.6 119.1 -22.1Q118.6 -23.5 117.5 -24.3Q116.5 -25.2 115 -25.6Q113.5 -26 111.7 -26Q109 -26 106.7 "
    "-24.9Q104.4 -23.8 102.9 -21.8Q101.5 -19.9 101.5 -17.3V0ZM137.3 -37.9V-44.9H146.4V-37.9ZM137.3 0V-32.7H14"
    "6.4V0ZM153.8 -12.8V-21.2H173.4V-12.8ZM180.8 11.7V-32.7H188.2L189 -27.5H189.5Q191.8 -30.8 195.1 -32.1Q198"
    ".4 -33.4 202.3 -33.4Q207.4 -33.4 211.2 -31.6Q214.9 -29.7 217 -25.9Q219.2 -22.1 219.2 -16.4Q219.2 -10.6 2"
    "17.1 -6.8Q215 -3 211.3 -1.1Q207.7 0.7 202.8 0.7Q200.3 0.7 198 0.2Q195.7 -0.3 193.7 -1.4Q191.8 -2.5 190.4"
    " -4.1H190V11.7ZM200 -6.7Q203.1 -6.7 205.3 -7.8Q207.5 -8.9 208.7 -11Q209.8 -13 209.8 -15.9V-16.8Q209.8 -1"
    "9.7 208.7 -21.8Q207.5 -23.8 205.3 -24.9Q203 -26 199.9 -26Q196.8 -26 194.6 -24.9Q192.3 -23.8 191.1 -21.7Q"
    "189.9 -19.6 189.9 -16.6V-16.1Q189.9 -13.9 190.6 -12.1Q191.3 -10.4 192.6 -9.2Q193.9 -8 195.8 -7.4Q197.7 -"
    "6.7 200 -6.7ZM245.5 0.7Q239.2 0.7 234.6 -1.2Q230 -3.1 227.6 -6.9Q225.2 -10.7 225.2 -16.4Q225.2 -22.1 227"
    ".6 -25.9Q230 -29.6 234.6 -31.5Q239.2 -33.4 245.5 -33.4Q251.8 -33.4 256.4 -31.5Q260.9 -29.6 263.4 -25.9Q2"
    "65.8 -22.1 265.8 -16.4Q265.8 -10.7 263.4 -6.9Q260.9 -3.1 256.4 -1.2Q251.8 0.7 245.5 0.7ZM245.5 -6.1Q248."
    "9 -6.1 251.4 -7.3Q253.8 -8.4 255.1 -10.5Q256.4 -12.7 256.4 -15.7V-17Q256.4 -20.1 255.1 -22.2Q253.8 -24.3"
    " 251.4 -25.5Q248.9 -26.6 245.5 -26.6Q242.1 -26.6 239.6 -25.5Q237.2 -24.3 235.9 -22.2Q234.6 -20.1 234.6 -"
    "17V-15.7Q234.6 -12.7 235.9 -10.5Q237.2 -8.4 239.6 -7.3Q242.1 -6.1 245.5 -6.1ZM288.7 0.7Q283.6 0.7 279.8 "
    "-1.1Q276.1 -3 273.9 -6.8Q271.8 -10.6 271.8 -16.3Q271.8 -22.1 273.9 -25.9Q276 -29.7 279.7 -31.6Q283.3 -33"
    ".4 288.2 -33.4Q290.7 -33.4 293 -32.9Q295.3 -32.3 297.3 -31.3Q299.2 -30.2 300.6 -28.6H301V-44.9H310.1V0H3"
    "02.8L302 -5.1H301.5Q299.2 -1.9 295.9 -0.6Q292.6 0.7 288.7 0.7ZM291.1 -6.7Q294.2 -6.7 296.5 -7.8Q298.7 -8"
    ".9 299.9 -11Q301.1 -13.1 301.1 -16.1V-16.6Q301.1 -18.8 300.4 -20.6Q299.7 -22.3 298.4 -23.5Q297.1 -24.7 2"
    "95.2 -25.3Q293.3 -26 291 -26Q287.9 -26 285.7 -24.9Q283.5 -23.8 282.3 -21.7Q281.2 -19.7 281.2 -16.8V-15.9"
    "Q281.2 -13 282.4 -10.9Q283.5 -8.9 285.7 -7.8Q287.9 -6.7 291.1 -6.7Z")


def num(value, digits=1):
    return f"{round(value, digits) + 0:.10g}"


def keyframes(name, steps):
    """steps: (percent of the loop, CSS declarations). Equal neighbours are dropped."""
    kept = [s for i, s in enumerate(steps)
            if i in (0, len(steps) - 1) or not steps[i - 1][1] == s[1] == steps[i + 1][1]]
    return f"@keyframes {name}{{" + "".join(f"{num(at, 2)}%{{{css}}}" for at, css in kept) + "}"


def text(x, y, content, fill, extra=""):
    content = content.replace("&", "&amp;").replace("<", "&lt;")
    return f'<text x="{num(x)}" y="{num(y)}" fill="{fill}"{" " + extra if extra else ""}>{content}</text>'


def svg(height, title, css, body, colors):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {height}" width="1200" height="{height}" '
            f'role="img" aria-labelledby="t"><title id="t">{title}</title><style>{STYLE}{css}{STILL}</style>'
            f'<rect width="1200" height="{height}" rx="16" fill="{colors["bg"]}"/>{body}</svg>\n')


# ---------------------------------------------------------------- the visit, computed

BEFORE, LEAVES, AFTER = 20, 480, 25  # s: empty booth, length of the visit, empty again


def visit():
    """One person, 8 minutes. Returns one point per 0.1 s and the status frames the firmware would send."""
    core = CoreStrategy()
    co2 = lagged = ROOM_CO2
    reading, counter, since_status, freed = 0, 0, 0.0, None
    points, frames = [], []
    i = 0
    while freed is None or i * DT - BEFORE < freed + AFTER:
        now = i * DT - BEFORE
        inside = 0 <= round(now, 3) < LEAVES
        lagged += (co2 - lagged) * DT / SENSOR_LAG
        if i % round(SENSOR_PERIOD / DT) == 0:
            reading = int(lagged + 0.5)
        before = core.pod.state
        fan = core(inside, True, reading)
        co2 = air_step(co2, int(inside), LEAK + MAX_FLOW * fan)
        state = STATES[core.pod.state]
        changed = core.pod.state != before
        percent = (core.pod.fan + 5) // 10  # pod_fan_percent()
        points.append((now, state, reading, percent, core.pod.light, co2))
        since_status += DT
        if changed or since_status > 1 - DT / 2:  # STATUS_MS
            since_status = 0.0
            frames.append((now, changed, status_frame(state, percent, core.pod.light, reading, counter % 256),
                           points[-1]))
            counter += 1
        if changed and state == "free":
            freed = now
        i += 1
    return points, frames


# ---------------------------------------------------------------- the hero

LOOP = 16  # s
PLOT = dict(left=400, right=930, top=290, bottom=462)
CO2_AXIS = (560, 1240)  # ppm


def hero(colors, points, frames):
    c = colors
    end = points[-1][0]
    changes = [f for f in frames if f[1]]
    enter, grace, purge, free = [f[0] for f in changes]
    # Simulated seconds to percent of the loop. The clock slows down around the 30 s wait, and shows the true time.
    warp = [(-BEFORE, 0), (0, 5), (LEAVES, 48), (purge, 62), (free, 84), (end, 88)]

    def loop_at(second):
        for (a, pa), (b, pb) in zip(warp, warp[1:]):
            if second <= b:
                return pa + (second - a) / (b - a) * (pb - pa)
        return warp[-1][1]

    def point_at(second):
        return points[min(len(points) - 1, round((second + BEFORE) / DT))]

    def x_at(second):
        return PLOT["left"] + (second + BEFORE) / (end + BEFORE) * (PLOT["right"] - PLOT["left"])

    def y_at(ppm):
        low, high = CO2_AXIS
        return PLOT["bottom"] - (ppm - low) / (high - low) * (PLOT["bottom"] - PLOT["top"])

    css, body = [], []
    rest = LEAVES - 20  # the moment shown when nothing moves: somebody inside, fan and CO2 up

    def animate(name, steps, timing="linear"):
        css.append(keyframes(name, steps) + f".{name}{{animation:{name} {LOOP}s {timing} -5s infinite}}")

    # Numbers: a column of values behind a small window, moved one line at a time.
    def ticker(name, x, y, width, rows, size, anchor="start", fill=c["ink"]):
        """rows: (percent of the loop, text, is it the resting one)."""
        rows = [r for i, r in enumerate(rows) if i == 0 or r[1] != rows[i - 1][1] or r[2]]
        step = round(size * 1.6)
        resting = next(i for i, r in enumerate(rows) if r[2])
        steps = [(0, "transform:translateY(0)")]
        steps += [(at, f"transform:translateY({-i * step}px)") for i, (at, _, _) in enumerate(rows) if i]
        steps.append((100, "transform:translateY(0)"))
        animate(name, steps, "step-end")
        css.append(f".{name}{{transform:translateY({-resting * step}px)}}")
        tx = 0 if anchor == "start" else width
        lines = "".join(text(tx, i * step + size, r[1], fill) for i, r in enumerate(rows))
        left = x if anchor == "start" else x - width
        body.append(f'<svg x="{num(left)}" y="{num(y - size)}" width="{width}" height="{round(size * 1.3)}">'
                    f'<g class="{name}" style="font-size:{size}px" text-anchor="{anchor}">'
                    f'{lines.replace("<text ", f"<text style=%font-size:{size}px% ".replace("%", chr(34)))}</g></svg>')

    grid = list(range(-BEFORE, LEAVES, 20)) + [LEAVES] + list(range(LEAVES + 5, round(end), 5))
    grid = sorted({float(s) for s in grid} | {f[0] for f in changes})

    # --- the booth, cut in half: 1.0 m by 2.1 m of air, at 210 pixels per metre
    left, right, ceiling, floor = 96, 306, 158, 599
    lamp_on = loop_at(enter)
    lamp_off = loop_at(purge)
    body.append(
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{c["lamp"]}" '
        f'stop-opacity="{c["glow"]}"/><stop offset="1" stop-color="{c["lamp"]}" stop-opacity="0"/></linearGradient></defs>'
        f'<rect x="{left - 14}" y="{ceiling - 76}" width="{right - left + 28}" height="{floor - ceiling + 92}" rx="20" '
        f'fill="{c["panel"]}" stroke="{c["ink"]}" stroke-width="2.5"/>'
        f'<rect x="{left}" y="{ceiling}" width="{right - left}" height="{floor - ceiling}" rx="8" fill="{c["bg"]}" '
        f'stroke="{c["ink"]}" stroke-width="1.5"/>'
        f'<path d="M{left + 8} {floor + 16}v8M{right - 8} {floor + 16}v8" stroke="{c["ink"]}" stroke-width="5"/>'
        f'<path d="M52 {floor + 25}H{right + 14}" stroke="{c["line"]}" stroke-width="2"/>')
    # lamp and its light
    animate("lamp", [(0, "opacity:0"), (lamp_on, "opacity:0"), (lamp_on + 2, "opacity:1"),
                     (lamp_off, "opacity:1"), (lamp_off + 2, "opacity:0"), (100, "opacity:0")])
    body.append(
        f'<rect x="166" y="{ceiling}" width="70" height="7" rx="2" fill="none" stroke="{c["ink"]}" stroke-width="1.5"/>'
        f'<g class="lamp"><path d="M166 {ceiling + 7}H236L{right - 2} {floor - 2}H{left + 2}z" fill="url(#g)"/>'
        f'<rect x="166" y="{ceiling}" width="70" height="7" rx="2" fill="{c["lamp"]}"/></g>')
    # fan: the angle is the sum of the real speed over the loop
    samples = [(loop_at(p[0]), p[3]) for p in points[::50]] + [(88, 0), (100, 0)]
    angle, turn = 0.0, [(0, 0.0)]
    for (a, fa), (b, fb) in zip(samples, samples[1:]):
        angle += (b - a) * (fa + fb) / 2
        turn.append((b, angle))
    whole = 360 * 11 / angle  # eleven turns, so the loop closes
    animate("fan", [(at, f"transform:rotate({num(v * whole)}deg)") for at, v in turn[::2] + turn[-1:]])
    css.append(".fan{transform-origin:201px 120px}")
    blade = "M201 116C194 108 195 99 203 95C209 101 208 110 203 117z"
    body.append(
        f'<circle cx="201" cy="120" r="29" fill="{c["bg"]}" stroke="{c["ink"]}" stroke-width="1.5"/><g class="fan">'
        + "".join(f'<path d="{blade}" transform="rotate({k * 72} 201 120)" fill="{c["second"]}"/>' for k in range(5))
        + f'</g><circle cx="201" cy="120" r="4" fill="{c["ink"]}"/>'
        f'<path d="M104 114h52M104 126h52M246 114h52M246 126h52" stroke="{c["line"]}" stroke-width="2"/>')
    # air, from the fan down to the gap at the floor
    animate("air", [(at, f"stroke-dashoffset:{num(-v * whole / 4.95)}") for at, v in turn[::2] + turn[-1:]])
    show = [(0, 0)] + [(at, fan / 100) for at, fan in samples[1::3]] + [(100, 0)]
    animate("flow", [(at, f"opacity:{num(v, 2)}") for at, v in show])
    css.append(".flow{opacity:.6}")
    body.append(f'<g class="flow"><path class="air" d="M150 {ceiling + 12}C112 230 110 330 110 {floor - 26}'
                f'M252 {ceiling + 12}C290 200 288 240 289 288M289 330C289 420 289 520 289 {floor - 26}" fill="none" '
                f'stroke="{c["second"]}" stroke-width="2.5" stroke-dasharray="14 26" stroke-linecap="round"/></g>')
    # stool, desk, screen
    body.append(
        f'<path d="M124 505H176M150 505V{floor - 3}M128 {floor - 2}H172M{right} 446H222M{right} 474L262 446" '
        f'fill="none" stroke="{c["ink"]}" stroke-width="2.5" stroke-linecap="round"/>'
        f'<path d="M236 443H270L282 402" fill="none" stroke="{c["ink"]}" stroke-width="2.5" stroke-linecap="round" '
        'stroke-linejoin="round"/>')
    # the person: limbs drawn thick in ink, then again a little thinner in the panel colour
    limbs = [("M154 484C148 452 149 424 156 398", 40), ("M158 488H222", 27), ("M223 489L219 586", 21),
             ("M219 588H238", 15), ("M159 392L164 372", 17)]
    arm = [("M156 404C158 432 164 446 180 448L236 436", 15)]

    def body_part(parts, head=""):
        ink = "".join(f'<path d="{d}" stroke-width="{w}"/>' for d, w in parts)
        fill = "".join(f'<path d="{d}" stroke-width="{w - 5}"/>' for d, w in parts)
        return (f'<g fill="none" stroke-linecap="round" stroke-linejoin="round"><g stroke="{c["ink"]}">{ink}</g>'
                f'{head}<g stroke="{c["panel"]}">{fill}</g></g>')

    head = (f'<ellipse cx="170" cy="349" rx="18.5" ry="23" transform="rotate(10 170 349)" fill="{c["panel"]}" '
            f'stroke="{c["ink"]}" stroke-width="2.5"/>')
    arrive, go = loop_at(0), loop_at(LEAVES)
    away = "opacity:0;transform:translate(-14px,-10px)"
    here = "opacity:1;transform:translate(0,0)"
    animate("person", [(0, away), (arrive - 2.5, away), (arrive, here), (go - 1, here), (go + 1.5, away), (100, away)],
            "ease-in-out")
    body.append(f'<g class="person">{body_part(limbs, head)}{body_part(arm)}</g>')

    # --- the signal: from the sensor on the wall to the curve
    y0 = y_at(point_at(-BEFORE)[2])
    sensor_y = 309
    body.append(
        f'<path d="M{right - 2} {sensor_y}H346C376 {sensor_y} 352 {num(y0)} 384 {num(y0)}H{PLOT["left"]}" fill="none" '
        f'stroke="{c["signal"]}" stroke-width="3"/>'
        f'<rect x="{right - 12}" y="{sensor_y - 13}" width="12" height="26" rx="3" fill="{c["signal"]}"/>')

    # --- curve of the sensor, fan underneath
    fan_top, fan_bottom = 486, 530
    curve = points[::round(SENSOR_PERIOD / DT)] + [points[-1]]
    line = "M" + "L".join(f"{num(x_at(p[0]))} {num(y_at(p[2]))}" for p in curve)
    fan = (f"M{PLOT['left']} {fan_bottom}L" + "L".join(
        f"{num(x_at(p[0]))} {num(fan_bottom - p[3] / 100 * (fan_bottom - fan_top))}" for p in curve)
        + f"L{PLOT['right']} {fan_bottom}z")
    body.append(f'<path d="{fan}" fill="{c["line"]}" fill-opacity=".45"/>'
                f'<path d="{line}" fill="none" stroke="{c["line"]}" stroke-width="2.5"/>')
    for ppm in (1200, 800, 700):
        body.append(f'<path d="M{PLOT["left"]} {num(y_at(ppm))}H{PLOT["right"]}" stroke="{c["line"]}" stroke-width="1.5"/>')
    # The part already lived is bright: a window slides right while the drawing inside it slides left as much.
    span = PLOT["right"] + 6 - PLOT["left"]
    edge = [(loop_at(s), x_at(s) - PLOT["left"]) for s, _ in warp]
    edge += [(98.5, edge[-1][1]), (98.6, edge[0][1]), (100, edge[0][1])]
    for name, sign in [("window", 1), ("inside", -1)]:
        animate(name, [(at, f"transform:translateX({num(sign * (x - span))}px)") for at, x in edge])
        css.append(f".{name}{{transform:translateX({num(sign * (x_at(rest) - PLOT['left'] - span))}px)}}")
    keep, gone = "opacity:1", "opacity:0"
    animate("trace", [(0, keep), (95, keep), (98, gone), (99, gone), (100, keep)])
    tall = fan_bottom - PLOT["top"] + 2
    body.append(f'<svg x="{PLOT["left"]}" y="{PLOT["top"]}" width="{span}" height="{tall}"><g class="window">'
                f'<svg width="{span}" height="{tall}"><g class="inside"><g class="trace">'
                f'<g transform="translate({-PLOT["left"]} {-PLOT["top"]})"><path d="{fan}" fill="{c["second"]}" '
                f'fill-opacity=".35" stroke="{c["second"]}" stroke-width="2"/><path d="{line}" fill="none" '
                f'stroke="{c["signal"]}" stroke-width="3.5" stroke-linejoin="round"/></g></g></g></svg></g></svg>')
    for ppm, label in [(1200, "1200 full speed"), (800, "800 speeds up"), (700, "700 purge ends")]:
        body.append(text(PLOT["right"] + 16, y_at(ppm) + 6, label, c["muted"], 'class="s"'))
    body.append(f'<path d="M{PLOT["left"]} {fan_bottom}H{PLOT["right"]}" stroke="{c["line"]}" stroke-width="1.5"/>'
                + text(PLOT["right"] + 16, fan_bottom - 8, "fan, 0 to 100 %", c["muted"], 'class="s"'))
    dot = [(loop_at(p[0]), f"transform:translate({num(x_at(p[0]))}px,{num(y_at(p[2]))}px)")
           for p in points[::50] + [points[-1]]]
    animate("dot", dot + [(97, dot[-1][1]), (97.1, dot[0][1]), (100, dot[0][1])])
    r = point_at(rest)
    css.append(f".dot{{transform:translate({num(x_at(r[0]))}px,{num(y_at(r[2]))}px)}}")
    body.append(f'<circle class="dot" r="8" fill="{c["signal"]}" stroke="{c["bg"]}" stroke-width="3"/>')

    def clock(second):
        second = max(0, round(second))
        return f"{second // 60}:{second % 60:02}"

    for second, label, anchor, shift in [(0, "0:00 sits down", "start", 0), (LEAVES, "leaves 8:00", "end", 2),
                                         (purge, "8:30 purge", "start", 0)]:
        body.append(f'<path d="M{num(x_at(second))} {fan_bottom}v10" stroke="{c["muted"]}" stroke-width="2"/>'
                    + text(x_at(second) + shift, fan_bottom + 30, label, c["muted"], f'class="s" text-anchor="{anchor}"'))

    # --- words and numbers
    body.append(f'<path transform="translate(397 116)" fill="{c["ink"]}" d="{TITLE}"/>'
                + text(400, 156, "a simulated office booth", c["muted"], 'style="font-size:24px"')
                + text(1148, 156, "simulated time, compressed", c["muted"], 'class="s" text-anchor="end"'))

    def rows(value):
        return [(loop_at(s), value(point_at(s)), s == rest) for s in grid]

    ticker("clock", 1148, 114, 150, rows(lambda p: clock(p[0])), 44, "end")
    for x, label in [(400, "state"), (655, "CO2, ppm"), (835, "fan, %"), (985, "light, %")]:
        body.append(text(x, 206, label, c["muted"], 'class="s"'))
    ticker("state", 400, 244, 230, rows(lambda p: p[1]), 32, fill=c["signal"])
    ticker("co2", 655, 244, 130, rows(lambda p: str(p[2])), 32)
    ticker("speed", 835, 244, 110, rows(lambda p: str(p[3])), 32)
    ticker("light", 985, 244, 110, rows(lambda p: str(p[4])), 32)

    # --- one frame at each change of state, and one of those sent every second
    y = 628
    sent = [f for f in frames if f[1] or abs(f[0] - 240) < 0.45][:5]
    body.append(f'<path d="M{right + 14} 584C366 584 344 {y} 382 {y}H1080" fill="none" stroke="{c["signal"]}" stroke-width="3"/>')
    body.append(text(634, y - 14, "CAN", c["muted"], 'class="s" text-anchor="middle"'))
    hidden, seen = "opacity:0", "opacity:1"
    trip = [(0, f"{hidden};transform:translate(515px,{y}px)")]
    for f in sent:
        at = loop_at(f[0])
        for after, x, look in [(0, 515, hidden), (.1, 515, seen), (2.8, 762, seen), (2.9, 762, hidden),
                               (3.5, 840, hidden), (3.6, 840, seen), (5.8, 1090, seen), (5.9, 1090, hidden)]:
            trip.append((at + after, f"{look};transform:translate({x}px,{y}px)"))
    trip.append((100, trip[0][1]))
    animate("frame", trip)
    css.append(f".frame{{transform:translate(634px,{y}px)}}")
    body.append(f'<rect class="frame" x="-15" y="-9" width="30" height="18" rx="4" fill="{c["signal"]}" '
                f'stroke="{c["bg"]}" stroke-width="3"/>')
    nodes = [(400, "firmware"), (740, "gateway"), (1067, "MQTT")]
    for x, label in nodes:
        width = len(label) * 13.3 + 28
        body.append(f'<rect x="{x}" y="{y - 23}" width="{num(width)}" height="46" rx="8" fill="{c["panel"]}" '
                    f'stroke="{c["ink"]}" stroke-width="2"/>' + text(x + 14, y + 8, label, c["ink"]))
    first = ([f for f in frames if f[0] < enter][-1][2].hex(" "), '"state":"free"')
    bus = [(0, first[0], False)] + [(loop_at(f[0]), f[2].hex(" "), i == 1) for i, f in enumerate(sent)]
    mqtt = [(0, first[1], False)] + [(loop_at(f[0]) + 5.8, f'"state":"{f[3][1]}"', i == 1) for i, f in enumerate(sent)]
    ticker("bytes", 400, y + 58, 320, bus, 22)
    ticker("json", 1148, y + 58, 290, mqtt, 22, "end")

    title = ("mini-pod, a simulated office booth. Somebody sits down: the light comes on, the CO2 rises and the fan "
             "follows. They leave: 30 seconds of waiting, then a purge. Each state goes over CAN to a gateway, then to MQTT.")
    return svg(720, title, "".join(css), "".join(body), c)


# ---------------------------------------------------------------- the architecture

def architecture(colors):
    c = colors
    loop = 12
    css, body = [], []

    def animate(name, steps, timing="linear"):
        css.append(keyframes(name, steps) + f".{name}{{animation:{name} {loop}s {timing} -3.6s infinite}}")

    status = status_frame("occupied", 42, 70, 1000, 7)
    assert status.hex(" ") == "01 03 2a 46 e8 03 07 47"  # the reference of docs/protocol.md
    command = bytes([35, 0, 0, 0, 0, 0, 0])
    command += bytes([crc8(command)])

    def box(x, y, width, height, name, *lines):
        body.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="{c["panel"]}" '
                    f'stroke="{c["ink"]}" stroke-width="2"/>'
                    + text(x + 22, y + 44, name, c["ink"], 'style="font-size:27px"')
                    + "".join(text(x + 22, y + 80 + 28 * i, one, c["muted"], 'style="font-size:20px"')
                              for i, one in enumerate(lines)))

    top, low = 118, 462
    # wires first, boxes over them
    lanes = {"status": top + 52, "command": top + 144}
    for y in lanes.values():
        body.append(f'<path d="M290 {y}H760" stroke="{c["muted"]}" stroke-width="2"/>')
    body.append(f'<path d="M960 {top + 100}H1040" stroke="{c["muted"]}" stroke-width="2"/>')
    body.append(f'<path d="M170 {low}V{top + 200}M290 {low + 75}H760" stroke="{c["signal"]}" stroke-width="3"/>')

    def packet(name, y, data, fill, steps):
        cell = 38
        cells = "".join(
            f'<rect x="{i * cell}" width="{cell - 3}" height="36" rx="5" fill="{fill}"/>'
            + text(i * cell + (cell - 3) / 2, 25, f"{byte:02x}", c["bg"], 'text-anchor="middle" style="font-size:21px;font-weight:600"')
            for i, byte in enumerate(data))
        animate(name, steps)
        css.append(f".{name}{{transform:translateX(84px)}}")
        body.append(f'<svg x="290" y="{y - 18}" width="470" height="36"><g class="{name}">{cells}</g></svg>')

    ease = ";animation-timing-function:cubic-bezier(.4,0,.3,1)"
    out_left, mid, out_right = "transform:translateX(-310px)", "transform:translateX(84px)", "transform:translateX(480px)"
    packet("status", lanes["status"], status, c["signal"],
           [(0, out_left), (18, out_left + ease), (28, mid), (42, mid + ease), (52, out_right), (100, out_right)])
    packet("command", lanes["command"], command, c["second"],
           [(0, out_right), (64, out_right + ease), (74, mid), (87, mid + ease), (97, out_left), (100, out_left)])
    body.append(text(525, top - 28, "CAN, 500 kbit/s", c["ink"], 'text-anchor="middle"')
                + text(525, top + 20, "0x101 status, every second", c["muted"], 'class="s" text-anchor="middle"')
                + text(525, top + 98, "occupied, 1000 ppm, fan 42 %", c["ink"], 'class="s" text-anchor="middle"')
                + text(525, top + 190, "0x201 command: light 35 %", c["muted"], 'class="s" text-anchor="middle"'))
    box(50, top, 240, 200, "firmware", "Zephyr, C", "100 ms loop", "watchdog", "run in QEMU")
    box(760, top, 200, 200, "gateway", "Linux, C", "one thread", "one poll()", "run on vcan")
    box(1040, top, 110, 200, "MQTT", "any", "client")
    # what the broker holds
    body.append(text(760, top + 242, "pod/demo/status", c["ink"], 'class="s"')
                + text(760, top + 270, '{"state":"occupied", ...', c["muted"], 'class="s"')
                + text(760, top + 296, ' "co2_ppm":1000,"fan":42, ...}', c["muted"], 'class="s"'))
    for name, start, stop, begin in [("publish", 960, 1040, 51), ("set", 1040, 960, 58)]:
        at = [f"opacity:{o};transform:translate({x}px,{top + 100}px)" for o, x in [(0, start), (1, start), (1, stop), (0, stop)]]
        animate(name, [(0, at[0]), (begin, at[0]), (begin + 1, at[1] + ease), (begin + 6, at[2]), (begin + 7, at[3]),
                       (100, at[3])])
        css.append(f".{name}{{opacity:0}}")
        body.append(f'<circle class="{name}" r="8" fill="{c["signal" if name == "publish" else "second"]}" '
                    f'stroke="{c["bg"]}" stroke-width="3"/>')
    # the shared file
    body.append(f'<path d="M62 {low}H258L290 {low + 32}V{low + 138}Q290 {low + 150} 278 {low + 150}H62Q50 {low + 150} 50 '
                f'{low + 138}V{low + 12}Q50 {low} 62 {low}z" fill="{c["panel"]}" stroke="{c["signal"]}" stroke-width="3"/>'
                f'<path d="M258 {low}V{low + 32}H290" fill="none" stroke="{c["signal"]}" stroke-width="3"/>'
                + text(72, low + 52, "core/pod.c", c["ink"], 'style="font-size:27px"')
                + text(72, low + 88, "control logic", c["muted"], 'style="font-size:20px"')
                + text(72, low + 116, "integers only", c["muted"], 'style="font-size:20px"')
                + text(525, low + 58, "the same file, compiled twice more", c["ink"], 'class="s" text-anchor="middle"')
                + text(525, low + 104, "never rewritten", c["muted"], 'class="s" text-anchor="middle"'))
    box(760, low, 390, 150, "simulator", "Python: a C library", "browser: 802 bytes of wasm")
    # the file leaves in both directions at once
    up, side = lambda y: f"transform:translate(170px,{y}px)", lambda x: f"transform:translate({x}px,{low + 75}px)"
    for name, start, stop in [("up", up(low), up(top + 200)), ("side", side(290), side(760))]:
        animate(name, [(0, "opacity:0;" + start), (3, "opacity:1;" + start + ease), (14, "opacity:1;" + stop),
                       (17, "opacity:0;" + stop), (100, "opacity:0;" + stop)])
        css.append(f".{name}{{opacity:0}}")
        body.append(f'<circle class="{name}" r="8" fill="{c["signal"]}" stroke="{c["bg"]}" stroke-width="3"/>')

    title = ("core/pod.c is compiled into the Zephyr firmware and into the simulator. The firmware sends CAN frame 0x101 to "
             "the Linux gateway, which publishes it over MQTT; a light command comes back as frame 0x201.")
    return svg(664, title, "".join(css), "".join(body), c)


if __name__ == "__main__":
    points, frames = visit()
    for theme, colors in THEMES.items():
        (HERE / f"hero-{theme}.svg").write_text(hero(colors, points, frames), encoding="utf-8")
        (HERE / f"architecture-{theme}.svg").write_text(architecture(colors), encoding="utf-8")
    for now, changed, frame, (_, state, co2, fan, light, _) in frames:
        if changed:
            print(f"{now:6.1f} s  {frame.hex(' ')}  {state}, {co2} ppm, fan {fan} %, light {light} %")
    print(f"highest reading {max(p[2] for p in points)} ppm")
