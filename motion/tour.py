import skia as s, math, subprocess, imageio_ffmpeg, sys
from functools import lru_cache
from math import sin, cos, pi

W, H = 1920, 1080
surface = s.Surface(W, H)
c = surface.getCanvas()
ink = "#0B372F"
dark = "#082D28"
lime = "#D0FA7E"
white = "#FAFBF5"
muted = "#546D65"
gray = "#EDF2EA"
coral = "#FFB686"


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
    family = {"i": "Georgia", "m": "Menlo"}.get(kind, "Helvetica Neue")
    style = {"b": s.FontStyle.Bold(), "i": s.FontStyle.Italic()}.get(
        kind, s.FontStyle.Normal()
    )
    f = s.Font(s.Typeface.MakeFromName(family, style), size)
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


def logo(x, y, z=1):
    scale(x, y, z)
    box(x - 38, y - 38, 76, 76, 22, lime)
    c.drawArc(
        s.Rect.MakeXYWH(x - 23, y - 23, 46, 46), 215, 302, False, paint(ink, 1, 6)
    )
    line(x - 20, y - 23, x - 20, y - 10, ink, 5)
    line(x - 20, y - 10, x - 7, y - 10, ink, 5)
    line(x - 9, y + 2, x - 3, y + 8, ink, 5)
    line(x - 3, y + 8, x + 11, y - 6, ink, 5)
    c.restore()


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


def card(x, y, w, h):
    for i in range(14, 0, -1):
        box(x - i * 2, y + 18 - i, w + 4 * i, h + 3 * i, 34 + i * 2, dark, 0.008)
    box(x, y, w, h, 36, "#FFFFFF")
    box(x, y, w, h, 36, ink, 0.12, 2)


# Recall / cinematic product walkthrough. Run from the repository root.

from math import exp

dark = "#061D1B"
mint = "#70F4CC"
blue = "#A7C9FF"
paper = "#F3F3E9"


def grad(x, y, r, color, alpha):
    p = s.Paint(AntiAlias=True)
    p.setShader(
        s.GradientShader.MakeRadial((x, y), r, [col(color, alpha), col(color, 0)])
    )
    c.drawCircle(x, y, r, p)


def arc(x, y, r, start, extent, h, w):
    c.drawArc(
        s.Rect.MakeXYWH(x - r, y - r, r * 2, r * 2),
        start,
        extent,
        False,
        paint(h, 1, w),
    )


def back(t, day=False):
    c.clear(col(paper if day else dark))
    grad(480 + 200 * sin(t), 220, 1170, mint, 0.12 if day else 0.17)
    grad(1610, 930 + 100 * cos(t), 900, lime, 0.24 if day else 0.14)
    for j in range(31):
        x = j * 74 - 155 + (t * 16) % 74
        line(x, 0, x, 1080, ink if day else mint, 1, 0.05)
    for j in range(16):
        line(0, 74 * j, 1920, 74 * j, ink if day else mint, 1, 0.05)


def fly(t, d=0.64):
    return 1 - E(t / d)


def reveal(st, x, y, size, t, h=ink, k="b", delay=0.04):
    w = font(size, k).measureText(st)
    x -= w / 2
    c.save()
    c.clipRect(s.Rect.MakeXYWH(-100, y - size, 2300, size * 1.28))
    for j, l in enumerate(st):
        a = fly(t - j * delay, 0.58)
        txt(l, x, y + size * 1.34 * a, size, h, k)
        x += font(size, k).measureText(l)
    c.restore()


def orbital(t, x, y, r, tilt=1):
    # Project a rotating toroidal ribbon. Light and line width vary with depth.
    for j in range(56):
        a = j * pi / 28 + t * 0.39
        z = sin(a)
        xx = x + r * cos(a)
        yy = y + r * z * 0.52
        c.save()
        c.translate(xx, yy)
        c.rotate(tilt * 22 + 28 * cos(a + t * 0.6))
        c.drawOval(
            s.Rect.MakeXYWH(-r * 0.29, -r * 0.49, r * 0.58, r * 0.98),
            paint(mint if j % 6 else lime, 0.16 + 0.11 * z, 1.7 + z),
        )
        c.restore()


def corner(n, title, day=False):
    h = ink if day else white
    logo(110, 94, 0.76)
    txt("Recall", 161, 110, 44, h)
    txt("0" + str(n) + "   /   " + title, 1835, 104, 24, h, "m", "r")


def intro(t):
    back(t)
    scale(960, 540, 1.25 - 0.25 * E(t / 0.9) + 0.12 * t, 12 - 18 * E(t / 2.8))
    orbital(t, -95, 495, 630)
    orbital(t + 2, 2025, 500, 660, -1)
    c.restore()
    scale(960, 530, 0.87 + 0.13 * E(t / 0.85) + 0.85 * E((t - 2.5) / 0.65))
    reveal("What should I", 960, 486, 140, t, white)
    reveal("solve next?", 960, 668, 178, t - 0.36, lime, "i")
    txt(
        "L E E T C O D E     +     C O D E F O R C E S",
        960,
        810,
        24,
        white,
        "m",
        "c",
        E(t - 1),
    )
    c.restore()


def profiles(t):
    back(t, True)
    corner(1, "PUBLIC HANDLES", True)
    reveal("Two profiles. One plan.", 960, 328, 100, t, ink, "b", 0.019)
    for i, (name, accent, st) in enumerate(
        [
            ("LeetCode", coral, "Skill totals  /  Hints"),
            ("Codeforces", blue, "Submissions  /  Ratings"),
        ]
    ):
        a = fly(t - 0.18 * i, 0.85)
        x = 190 + 810 * i + (i * 2 - 1) * a * 990
        scale(
            x + 364,
            590,
            1 + 0.055 * sin(t * 2 + i),
            (-1 if i == 0 else 1) * (a * 18 + 3),
        )
        card(x, 448, 724, 255)
        dot(x + 112, 575, 66, accent)
        txt("</>" if not i else "CF", x + 112, 592, 46, ink, "m", "c")
        txt(name, x + 217, 561, 60)
        txt(st, x + 220, 626, 27, muted, "m")
        c.restore()
    a = E((t - 1.42) / 0.3)
    scale(960, 876, max(0.001, pop((t - 0.65) / 0.54)) - 0.07 * sin(pi * a))
    box(720, 813, 480, 120, 60, ink if a < 0.5 else lime)
    txt(
        "Sync now" if a < 0.5 else "Synced",
        960,
        888,
        43,
        white if a < 0.5 else ink,
        "b",
        "c",
    )
    c.restore()
    pointer(
        1720 - 625 * E((t - 0.55) / 1.03) + 500 * E((t - 1.8) / 0.65),
        1100 - 220 * E((t - 0.55) / 1.03) + 350 * E((t - 1.8) / 0.65),
        t - 1.57,
    )
    for i in range(28):
        a = i * pi / 14
        d = E((t - 1.55) / 1.1)
        if d > 0:
            dot(
                960 + cos(a) * (255 + d * 800),
                875 + sin(a) * (88 + d * 800),
                6 * (1 - d),
                mint,
            )


def picks(t):
    back(t)
    corner(2, "TODAY    /    EXAMPLE")
    # An animated camera tracks between the two primary cards.
    L = E((t - 1.55) / 0.8) - E((t - 4.12) / 1.04)
    R = E((t - 4.12) / 1.04) - E((t - 7.2) / 0.81)
    c.save()
    c.translate(960, 540)
    c.scale(1 + 0.73 * (L + R), 1 + 0.73 * (L + R))
    c.translate(-960 + 409 * (L - R), -540 - 58 * (L + R))
    reveal("Today", 960, 305 - 120 * (L + R), 135, t, white)
    for i, (name, topic, title, badge, reason) in enumerate(
        [
            (
                "LEETCODE",
                "Stack",
                "Daily Temperatures",
                "Topic practice",
                "Hints on 3 of 5 stack problems.",
            ),
            (
                "CODEFORCES",
                "Math",
                "Watermelon",
                "Rating 800",
                "2 of 6 math problems still open.",
            ),
        ]
    ):
        x = 170 + 810 * i + 220 * (L if i else -R)
        y = 378 + fly(t - 0.19 * i, 0.81) * 860
        v = E((t - (2.68 if not i else 5.53)) / 0.33)

        scale(x + 385, y + 240, 1, (-1 if not i else 1) * fly(t - 0.19 * i, 0.82) * 13)
        box(x, y, 770, 498, 42, white)
        dot(x + 63, y + 61, 13, blue if i else coral)
        txt(name, x + 100, y + 70, 26, ink, "m")
        txt(badge, x + 710, y + 70, 22, muted, "m", "r")
        txt("Practice  /  " + topic, x + 49, y + 150, 31, "#097657")
        txt(title, x + 48, y + 230, 61)
        txt("Why this problem?", x + 48, y + 302, 31, ink)
        txt("–" if v > 0.5 else "+", x + 682, y + 304, 40)
        txt(reason, x + 49, y + 349 + 22 * (1 - v), 29, muted, "r", "l", v)
        box(x + 48, y + 385, 313, 79, 20, ink)
        txt("Open problem", x + 204, y + 435, 28, white, "b", "c")
        box(x + 378, y + 385, 341, 79, 20, gray)
        txt("Needed hint", x + 549, y + 435, 28, ink, "b", "c")
        c.restore()
        age = t - (2.68 if not i else 5.53)
        if -0.71 < age < 1.13:
            pointer(
                x + 686 + 270 * fly(age + 0.71, 0.71) + 380 * E((age - 0.46) / 0.67),
                y + 299 + 420 * fly(age + 0.71, 0.71) + 420 * E((age - 0.46) / 0.67),
                age,
            )
    txt(
        "01   /   REVIEW          +          02   /   NEW PROBLEMS",
        960,
        988,
        24,
        lime,
        "m",
        "c",
    )
    c.restore()


def model(t):
    back(t)
    corner(3, "CODEFORCES    /    TRAINING")
    scale(1410, 550, 1 + 0.07 * t, 23 * t)
    orbital(t, 1410, 550, 329)
    c.restore()
    for j in range(3):
        arc(
            1410,
            550,
            275 + j * 23,
            t * 48 + j * 74,
            260 * E((t - j * 0.1) / 1.3),
            [lime, mint, blue][j],
            6,
        )
    txt("AUC", 1410, 503, 36, white, "m", "c")
    txt(f"{0.6877 * E(t / 1.48):.3f}", 1410, 632, 113, lime, "b", "c")
    txt("PUBLIC ACCOUNTS", 130, 350, 30, mint, "m")
    txt(f"{round(10000 * E(t / 1.34)):,}", 118, 569, 225, white)
    txt("One trained model.", 132, 692, 78, lime, "i")
    txt("LightGBM   /   39,510 test attempts", 137, 795, 31, white, "m")


def review(t):
    back(t, True)
    corner(4, "SPACED REVIEW", True)
    reveal("Remember it tomorrow?", 960, 301, 103, t, ink, "b", 0.018)
    z = E((t - 0.38) / 0.92) - E((t - 2.21) / 0.84)
    scale(960, 540, 1 + 0.45 * z)
    c.translate(-145 * z, 0)
    card(345, 400, 1230, 347)
    txt("Two Sum", 418, 536, 74)
    txt("REVIEW DUE", 420, 623, 29, muted, "m")
    a = E((t - 1.64) / 0.28)
    scale(1210, 572, 1 - 0.08 * sin(pi * a))
    box(930, 496, 553, 148, 33, lime if a > 0.5 else ink)
    txt(
        "Solved alone" if a < 0.5 else "Next in 3 days",
        1206,
        588,
        52,
        white if a < 0.5 else ink,
        "b",
        "c",
    )
    c.restore()
    pointer(
        1650 - 335 * E((t - 0.69) / 1.05) + 570 * E((t - 2.05) / 0.65),
        1000 - 413 * E((t - 0.69) / 1.05) + 550 * E((t - 2.05) / 0.65),
        t - 1.76,
    )
    c.restore()
    for j, num in enumerate([1, 3, 7, 14, 30]):
        x = 430 + j * 265
        v = E((t - 2.43 - j * 0.18) / 0.48)
        if j < 4:
            line(x, 893, x + 265 * v, 893, ink, 4)
        if v:
            dot(x, 893, 72 * v, lime if j == 1 else ink)
            txt(str(num) + "d", x, 907, 38, ink if j == 1 else white, "b", "c", v)


def outro(t):
    back(t)
    orbital(t, 32, 581, 559)
    orbital(t + 1, 1930, 440, 538)
    scale(960, 490, 0.72 + 0.28 * pop(t / 0.9))
    logo(710, 483, 2.2)
    txt("Recall", 841, 539, 169, white)
    c.restore()
    reveal("Know what to practice.", 960, 718, 69, t - 0.48, lime, "i", 0.016)
    txt(
        "github.com/yugam-dtu/dsa-tracker",
        960,
        868,
        27,
        white,
        "m",
        "c",
        E((t - 1) / 0.54),
    )


def frame(t):
    starts = [0, 3, 6, 14, 18, 22.5]
    i = max(j for j, x in enumerate(starts) if x <= t)
    c.save()
    [intro, profiles, picks, model, review, outro][i](t - starts[i])
    c.restore()
    for j, start in enumerate(starts[1:]):
        dt = t - start
        if abs(dt) < 0.4:
            if j % 2 == 0:
                for m, h in enumerate([mint, lime, dark]):
                    r = 1500 * E(1 - (abs(dt - 0.04 * m) / 0.28))
                    if r:
                        dot(960, 540, r, h)
            else:
                for m, h in enumerate([blue, ink, lime]):
                    x = -2900 + 5500 * E((dt + 0.36 - m * 0.045) / 0.62)
                    c.save()
                    c.skew(-0.16, 0)
                    box(x, -50, 2680, 1200, 15, h)
                    c.restore()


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
        for t in [2, 5, 7.4, 9.6, 12.7, 16, 21.8, 25]:
            frame(t)
            surface.makeImageSnapshot().resize(640, 360).save(
                ".tools/film/new" + str(t) + ".png", s.kPNG
            )
    else:
        render()
