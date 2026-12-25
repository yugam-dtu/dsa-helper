import skia as s, subprocess, imageio_ffmpeg, sys
from functools import lru_cache
from math import sin, pi

W, H = 1920, 1080
surface = s.Surface(W, H)
c = surface.getCanvas()
ink = dark = "#171716"
white = "#ffffff"
muted = "#60605c"
rule = "#dededb"
fire = "#d74725"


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
    face = (
        s.Typeface.MakeFromFile("static/hand.ttf")
        if kind == "hand"
        else s.Typeface.MakeFromName(
            "Helvetica Neue",
            s.FontStyle.Bold() if kind in ("b", "i") else s.FontStyle.Normal(),
        )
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


# Each scene is a typeset illustration using fictional practice data.
def chart(t):
    scale(1370, 540, 0.94 + 0.06 * E(t), 0)

    box(992, 225, 750, 635, 12, white)
    txt("Practice history", 1040, 304, 45, ink, "b")
    txt("Example week", 1700, 300, 30, muted, "s", "r")
    line(1050, 360, 1051, 744, ink, 4)
    line(1051, 744, 1695, 743, ink, 4)
    pts = [1, 3, 3, 7, 9, 10, 12]
    for i, n in enumerate(pts):
        x, y = 1080 + 98 * i, 740 - n * 29
        txt("Mon Tue Wed Thu Fri Sat Sun".split()[i], x, 807, 30, ink, "hand", "c")
        f = E((t - 0.25) / 2.1) * 6 - i + 1
        if i and f > 0:
            line(
                x - 98,
                740 - pts[i - 1] * 29,
                x - 98 + 98 * min(1, f),
                740 - 29 * (pts[i - 1] + (n - pts[i - 1]) * min(1, f)),
                fire,
                6,
            )
        if f >= 1:
            dot(x, y, 8, fire)
            txt(str(n), x, y - 20, 34, ink, "hand", "c")
    c.restore()


def frame(t):
    starts = [0, 4, 8, 13, 18, 22, 26]
    i = max(j for j, start in enumerate(starts) if start <= t)
    u = t - starts[i]
    c.clear(col(white))
    box(132, 68, 59, 59, 12, ink)
    for points in [
        (144, 110, 157, 110),
        (157, 110, 157, 97),
        (157, 97, 170, 97),
        (170, 97, 170, 84),
        (170, 84, 180, 84),
    ]:
        line(*points, white, 4)
    dot(177, 112, 5, fire)
    txt("Recall", 210, 119, 60, ink)
    txt("PRODUCT TOUR     /     0" + str(i + 1), 1780, 111, 25, muted, "s", "r")
    line(132, 165, 1780, 165, rule, 2)
    headlines = [
        ("Your daily", "DSA practice."),
        ("Start with", "your history."),
        ("One review,", "from memory."),
        ("Choose your", "next problem."),
        ("Follow a", "topic."),
        ("Watch your", "progress."),
    ]
    notes = [
        ("A daily plan for LeetCode", "and Codeforces."),
        ("Sync your latest 20 LeetCode accepts.", "Link Codeforces from Account."),
        ("Solved alone? Your first review", "moves ahead three days."),
        ("Switch platforms in Next 10.", "Open a pick to see why it fits."),
        ("Work through Striver A2Z or CP-31.", "Open either sheet from Today."),
        ("Darker green means more", "problems solved that day."),
    ]
    scale(960, 540, 1 + 0.026 * E(u / 4))
    for j, word in enumerate(headlines[i]):
        k = E((u - 0.1 * j + 0.14) / 0.65)
        txt(
            word,
            145,
            462 + 127 * j + 40 * (1 - k),
            109,
            ink,
            "b" if j == 0 else "i",
            a=k,
        )
    for j, word in enumerate(notes[i]):
        txt(word, 151, 703 + j * 50, 39, muted, "s", a=E((u - 0.26) / 0.56))
    if i == 0:
        chart(u)
    elif i == 5:
        colors = ["#edf1ef", "#afe9b9", "#60cd85", "#1f995f", "#09623d"]
        txt("Solve calendar", 1000, 353, 46)
        txt("Example", 1740, 353, 28, muted, "s", "r")
        for week in range(18):
            for day in range(7):
                level = (
                    ((week * 19 + day * 11 + day * week * 3) % 13) % 5
                    if (day + week * 3) % 5
                    else 0
                )
                k = E((u - 0.08 * week - 0.045 * day) / 0.45)
                box(1000 + week * 42, 410 + day * 42, 35, 35, 6, colors[0])
                box(1000 + week * 42, 410 + day * 42, 35, 35, 6, colors[level], k)
        txt("0", 1490, 778, 30, muted, "s")
        for j, color in enumerate(colors):
            box(1525 + 35 * j, 752, 29, 29, 4, color)
        txt("4+", 1710, 778, 30, muted, "s")
    else:
        click = 2.25
        z = E((u - click) / 0.35)
        scale(1360, 530, 0.89 + 0.11 * E((u + 0.1) / 0.7) + 0.048 * E((u - 1) / 1.3))
        line(990, 256, 990, 828, rule, 2)
        label, title, desc, button, result = [
            (
                "ACCOUNT",
                "LeetCode",
                "Public handle     /     student",
                "Sync now",
                "History synced",
            ),
            (
                "REVIEW",
                "Two Sum",
                "Array    /    Hint used yesterday",
                "Solved",
                "Next review in 3 days",
            ),
            (
                "NEXT 10",
                "Daily Temperatures",
                "LeetCode    /    Stack",
                "Codeforces",
                "Rating-based pick",
            ),
            (
                "CP-31",
                "Halloumi Boxes",
                "800    /    Codeforces",
                "Solved",
                "1 of 372 solved",
            ),
        ][i - 1]
        if i == 3 and z > 0.5:
            title, desc = "Watermelon", "Codeforces    /    Math"
        txt(label, 1050, 348, 28, fire, "s")
        txt(title, 1050, 473, min(75, int(63000 / font(100, "b").measureText(title))))
        txt(desc, 1050, 552, 36, ink, "s")
        line(1050, 608, 1680, 608, rule, 2)
        box(1050, 665, 290 + 260 * z, 92, 12, ink if z < 0.5 else rule)
        txt(
            button if z < 0.5 else result,
            1195 + 130 * z,
            724,
            34,
            white if z < 0.5 else ink,
            "s",
            "c",
        )
        k = E((u - 0.78) / 1.39)
        pointer(
            1820 - 566 * k + 250 * E((u - 2.6) / 0.82),
            891 - 163 * k - 85 * sin(pi * k) + 118 * E((u - 2.6) / 0.82),
            u - click,
        )
        c.restore()
    c.restore()
    line(132, 969, 1780, 969, rule, 3)
    line(132, 969, 132 + 1648 * t / 26, 969, fire, 5)
    for at in starts[1:-1]:
        if abs(t - at) < 0.34:
            k = E((t - at + 0.34) / 0.68)
            box(-2210 + 4210 * k, 0, 2190, 1080, 0, fire)
            box(-2160 + 4210 * k, 0, 2050, 1080, 0, white)


def render():
    fps = 30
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
        for t in [3, 7, 11, 14, 17, 21, 25]:
            frame(t)
            surface.makeImageSnapshot().resize(640, 360).save(
                ".tools/film/new" + str(t) + ".png", s.kPNG
            )
    else:
        render()
