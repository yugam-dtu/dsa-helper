import skia as s, math, subprocess, imageio_ffmpeg, sys
from functools import lru_cache
from math import sin, cos, pi

W, H = 1920, 1080
surface = s.Surface(W, H)
c = surface.getCanvas()
ink = dark = "#080808"
white = "#ffffff"
gray = "#c7c7c7"


def col(h, a=1):
    return s.ColorSetARGB(int(255 * max(0, min(1, a))), *bytes.fromhex(h[1:]))


def paint(h, a=1, sw=0):
    p = s.Paint(AntiAlias=True, Color=col(h, a))
    if sw:
        p.setStyle(s.Paint.kStroke_Style)
        p.setStrokeWidth(sw)
        p.setStrokeCap(s.Paint.kRound_Cap)
    return p


def box(x, y, w, h, r, color, a=1, sw=0):
    c.drawRoundRect(s.Rect.MakeXYWH(x, y, w, h), r, r, paint(color, a, sw))


def dot(x, y, r, color, a=1, sw=0):
    c.drawCircle(x, y, r, paint(color, a, sw))


def line(x, y, X, Y, color, sw=2, a=1):
    c.drawLine(x, y, X, Y, paint(color, a, sw))


@lru_cache(None)
def font(size, kind):
    if kind == "m":
        f = s.Font(s.Typeface.MakeFromName("Menlo", s.FontStyle.Bold()), size)
    else:
        v = s.FontArguments.VariationPosition
        coords = v.Coordinates([v.Coordinate(0x77676874, 800 if kind == "b" else 600)])
        face = s.Typeface.MakeFromFile("static/baloo.ttf").makeClone(
            s.FontArguments().setVariationDesignPosition(v(coords))
        )
        f = s.Font(face, size)
    f.setSubpixel(True)
    f.setEdging(s.Font.Edging.kAntiAlias)
    return f


def txt(t, x, y, size, h=ink, k="b", align="l", a=1):
    f = font(size, k)
    w = f.measureText(t)
    c.drawString(t, x - w * {"c": 0.5, "r": 1, "l": 0}[align], y, f, paint(h, a))


def E(t):
    u = max(0, min(1, t))
    return u * u * u * (10 + u * (-15 + 6 * u))


def pop(t):
    u = max(0, min(1, t)) - 1
    return 1 + 2.5 * u**3 + 1.5 * u * u


def scale(x, y, z, rot=0):
    c.save()
    c.translate(x, y)
    c.scale(z, z)
    c.rotate(rot)
    c.translate(-x, -y)


def pointer(x, y, age):
    scale(x, y, 1 - 0.19 * sin(pi * E((age + 0.1) / 0.22)))
    path = s.Path()
    path.moveTo(x, y)
    for X, Y in [(11, 65), (26, 49), (43, 78), (57, 70), (40, 42), (62, 39)]:
        path.lineTo(x + X, y + Y)
    path.close()
    c.drawPath(path, paint(white, 1, 7))
    c.drawPath(path, paint(dark))
    c.restore()
    if 0 < age < 0.62:
        dot(x, y, 13 + 84 * age / 0.62, ink, 1 - age / 0.62, 4)


def rect(x, y, w, h, fill=white, stroke=5):
    box(x, y, w, h, 0, fill)
    box(x, y, w, h, 0, ink, 1, stroke)


def window(x, y, w, h, label):
    box(x + 16, y + 16, w, h, 0, ink)
    rect(x, y, w, h)
    for i in range(6):
        line(x + 15, y + 16 + 7 * i, x + w - 15, y + 16 + 7 * i, ink, 3)
    width = font(25, "m").measureText(label) + 52
    box(x + w / 2 - width / 2, y + 5, width, 55, 0, white)
    txt(label, x + w / 2, y + 43, 25, ink, "m", "c")
    line(x, y + 66, x + w, y + 66, ink, 5)


def button(x, y, w, text, active=False):
    rect(x, y, w, 87, ink if active else gray)
    txt(text, x + w / 2, y + 57, 36, white if active else ink, "b", "c")


def icon(name):
    dom = s.SVGDOM.MakeFromStream(s.FILEStream("static/" + name + ".svg"))
    return dom


buddy = icon("buddy")
mac = icon("mac")


def draw_icon(dom, x, y, w, h):
    c.save()
    c.translate(x, y)
    dom.setContainerSize(s.Size.Make(w, h))
    dom.render(c)
    c.restore()


c.clear(col(white))
for x in range(0, W, 10):
    for y in range(0, H, 10):
        dot(x, y, 1.6, ink, 0.6)
pattern = surface.makeImageSnapshot()


def desktop():
    c.drawImage(pattern, 0, 0)
    rect(0, 0, W, 85, gray)
    draw_icon(mac, 34, 13, 58, 58)
    for x, label in [
        (112, "Recall"),
        (315, "Preview"),
        (515, "Tour"),
        (665, "How it works"),
        (969, "FAQ"),
        (1710, "Sign in"),
    ]:
        txt(label, x, 58, 40)


def intro(t):
    desktop()
    box(0, 88, W, 849, 0, white)
    line(0, 937, W, 937, ink, 5)
    for j, word in enumerate(["Hello.", "I’m Recall."]):
        a = E((t - 0.2 * j) / 0.68)
        txt(word, 206, 332 + j * 142 + 55 * (1 - a), 155, ink, "b", "l", a)
    txt(
        "Your next LeetCode and Codeforces",
        212,
        566,
        47,
        ink,
        "r",
        "l",
        E((t - 0.32) / 0.6),
    )
    txt(
        "problems, in one daily plan.", 212, 619, 47, ink, "r", "l", E((t - 0.47) / 0.6)
    )
    button(212, 680, 367, "Start practicing", 2.69 < t < 2.94)
    scale(1330, 480, max(0.001, pop((t - 0.14) / 0.88)), (1 - E(t / 0.95)) * 13)
    draw_icon(buddy, 993, 190 + 7 * sin(3 * t), 707, 553)
    c.restore()
    txt("Quick links", 212, 847, 49)
    for j, label in enumerate(["Preview", "Try a review", "Watch tour", "GitHub"]):
        x = 210 + j * 375
        rect(x, 883, 375, 108, gray)
        txt(label, x + 34, 951, 39)
        line(x + 300, 960, x + 340, 920, ink, 5)
        line(x + 310, 920, x + 340, 920, ink, 5)
        line(x + 340, 920, x + 340, 950, ink, 5)
    pointer(
        1760 - 1289 * E((t - 1.55) / 1.15), 1160 - 401 * E((t - 1.55) / 1.15), t - 2.7
    )


def sync(t):
    desktop()
    scale(960, 542, max(0.01, pop(t / 0.62)))
    window(238, 199, 1444, 710, "01  /  PUBLIC HANDLES")
    txt("Two profiles. One plan.", 345, 429, 95)
    for i, label in enumerate(["LeetCode", "Codeforces"]):
        x = 345 + i * 640
        txt(label, x, 555, 48)
        rect(x, 594, 595, 97)
        st = ["alex_stack", "alex_math"][i][: int(10 * E((t - 0.45 - i * 0.45) / 0.8))]
        txt(st, x + 31, 658, 40, ink, "m")
        if t < 2 and len(st) < 10:
            box(x + 35 + len(st) * 24, 613, 4, 58, 0, ink)
    button(345, 747, 364, "Synced" if t > 2.33 else "Sync now", t > 2.23)
    for i in range(18):
        rect(
            766 + 44 * i, 763, 37, 55, ink if i < 18 * E((t - 2.26) / 0.8) else white, 3
        )
    c.restore()
    pointer(
        1630 - 1021 * E((t - 1.37) / 0.88),
        1110 - 301 * E((t - 1.37) / 0.88) + 340 * E((t - 2.48) / 0.48),
        t - 2.25,
    )


def today(t):
    desktop()
    # Pan between columns of the same window. Keep the active card centered.
    a = E((t - 1.64) / 0.8) - E((t - 4.57) / 0.88)
    b = E((t - 4.57) / 0.88) - E((t - 7.55) / 0.72)
    zoom = 1 + 0.95 * (a + b)
    c.save()
    c.translate(960, 540)
    c.scale(zoom, zoom)
    c.translate(-960 - 539 * b, -540 - 96 * (a + b))
    window(106, 155, 1708 + 300 * b, 814, "02  /  TODAY    •    EXAMPLE")
    txt("Today", 167, 358, 109)
    txt("One review and two fresh problems.", 610, 341, 44, ink, "r")
    for j, (label, topic, name, why, detail) in enumerate(
        [
            (
                "REVIEW",
                "Due today",
                "Two Sum",
                "You used a hint last time.",
                "Try it from memory.",
            ),
            (
                "LEETCODE",
                "Practice · Stack",
                "Daily Temperatures",
                "You needed hints on 3 of",
                "5 rated stack problems.",
            ),
            (
                "CODEFORCES",
                "Practice · Math",
                "Watermelon",
                "2 of 6 math problems",
                "still have no accepted solve.",
            ),
        ]
    ):
        x = 164 + j * 539 + 250 * ((j - 1) * a + (j - 2) * b)
        y = 418
        scale(x + 256, y + 233, max(0.001, pop((t - 0.14 * j) / 0.68)))
        rect(x, y, 514, 458, gray if j == 0 else white)
        txt("0" + str(j + 1) + " / " + label, x + 25, y + 57, 26, ink, "m")
        txt(topic, x + 25, y + 123, 37)
        txt(name, x + 25, y + 186, 48)
        line(x + 25, y + 196, x + 25 + font(48, "b").measureText(name), y + 196, ink, 3)
        age = t - [99, 3.1, 6.02][j]
        txt(("– " if age >= 0 else "+ ") + "Why this problem?", x + 25, y + 252, 33)
        v = E(age / 0.23)
        txt(why, x + 26, y + 303 + 10 * (1 - v), 33, ink, "r", "l", v)
        txt(detail, x + 26, y + 343 + 10 * (1 - v), 33, ink, "r", "l", v)
        for k, st in enumerate(["Solved", "Needed hint"]):
            rect(x + 25 + k * 237, y + 370, 226, 62, white, 3)
            txt(st, x + 138 + k * 237, y + 411, 29, ink, "b", "c")
        c.restore()
    c.restore()
    for trigger in (3.1, 6.02):
        age = t - trigger
        if -0.6 < age < 1:
            pointer(
                1510 - 470 * E((age + 0.6) / 0.6) + 1000 * E((age - 0.12) / 0.58),
                1160 - 510 * E((age + 0.6) / 0.6) + 480 * E((age - 0.12) / 0.58),
                age,
            )


def research(t):
    desktop()
    window(170, 165, 1580, 785, "03  /  CODEFORCES    •    TEST RESULTS")
    txt(f"{round(10000 * E(t / 1.25)):,}", 270, 468, 166)
    txt("public accounts", 278, 542, 61)
    txt("Predicting a solve within 7 days", 280, 648, 42, ink, "r")
    txt("39,510 test attempts", 280, 730, 33, ink, "m")
    for i, (name, n) in enumerate(
        [("Rating only", 0.558), ("Logistic regression", 0.677), ("LightGBM", 0.688)]
    ):
        y = 365 + i * 159
        v = E((t - 0.23 * i) / 1.2)
        txt(name, 1010, y, 39)
        txt(f"{v * n:.3f}", 1650, y, 34, ink, "m", "r")
        rect(1010, y + 26, 641, 59)
        box(1016, y + 32, 628 * n * v, 47, 0, ink if i == 2 else gray)
    txt("AUC  /  HIGHER IS BETTER", 1010, 864, 25, ink, "m")


def review(t):
    desktop()
    z = E((t - 0.15) / 0.88) - E((t - 1.88) / 0.8)
    scale(960, 530, 1 + 0.28 * z)
    window(307, 182, 1306, 578, "04  /  REVIEW")
    txt("Two Sum", 405, 421, 107)
    txt("First review   /   Array", 414, 499, 39, ink, "m")
    button(411, 565, 455, "Used a hint")
    button(906, 565, 590, "Next in 3 days" if t > 1.56 else "Solved alone", t > 1.5)
    c.restore()
    pointer(
        1790 - 430 * E((t - 0.54) / 0.98) + 760 * E((t - 1.74) / 0.76),
        1190 - 542 * E((t - 0.54) / 0.98) + 550 * E((t - 1.74) / 0.76),
        t - 1.52,
    )
    for j, label in enumerate(["1 day", "3 days", "7 days", "14 days", "30 days"]):
        x = 310 + j * 268
        scale(x + 117, 905, max(0.001, pop((t - 2.23 - j * 0.14) / 0.53)))
        button(x, 854, 232, label, j == 1)
        c.restore()


def end(t):
    desktop()
    scale(960, 570, max(0.01, pop(t / 0.63)))
    window(220, 197, 1480, 716, "RECALL")
    draw_icon(buddy, 307, 349, 537, 420)
    txt("Recall", 919, 531, 157)
    txt("Make practice a habit.", 926, 628, 56)
    button(929, 697, 450, "Start practicing", t > 2.45)
    c.restore()
    pointer(
        1670 - 430 * E((t - 1.34) / 1.12), 1100 - 340 * E((t - 1.34) / 1.12), t - 2.45
    )


def frame(t):
    starts = [0, 3.2, 6.7, 15.3, 18.8, 22.8]
    i = max(j for j, start in enumerate(starts) if start <= t)
    [intro, sync, today, research, review, end][i](t - starts[i])
    for start in starts[1:]:
        if abs(t - start) < 0.31:
            for n in range(18):
                k = E((t - start + 0.255 - 0.002 * n) / 0.48)
                box(-3400 + 5350 * k, n * 60, 3380, 61, 0, ink)
                box(-3200 + 5350 * k, n * 60, 3100, 53, 0, gray)


def render():
    fps = 60
    proc = subprocess.Popen(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            "1920x1080",
            "-r",
            str(fps),
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            "static/recall.mp4",
        ],
        stdin=subprocess.PIPE,
    )
    for i in range(26 * fps):
        frame(i / fps)
        proc.stdin.write(surface.makeImageSnapshot().tobytes())
    proc.stdin.close()
    sys.exit(proc.wait())


if __name__ == "__main__":
    if len(sys.argv) > 1:
        for t in [2, 5, 8, 10.7, 13.7, 17, 22, 25]:
            frame(t)
            surface.makeImageSnapshot().resize(640, 360).save(
                ".tools/film/new" + str(t) + ".png", s.kPNG
            )
    else:
        render()
