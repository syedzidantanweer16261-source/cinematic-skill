"""Make That Ten: the UK's earned-settlement rules, explained on one slate policy board.

Built only from code: no photos, no real person's likeness. Every number on screen is a sourced figure
(see script.json fact_notes). World units are 4K pixels at zoom 1.

Board layout (x, y centres):
  row -6000:  T02 title (2400) · T03 Brexit (13000) · T04 net-migration bar (26500) · T07 politics (38000) · T08 earned (50000)
  row     0:  T01 map (-9500) · T01 year strip (2400) · T05 queue (15000 / 26500) · T06 why (38000) · T09 levels (50000)
  row +7000:  T15 end card (-9500) · T14 debate (2400) · T13 the drop (15000) · T12 rush (26500) · T11 strip again (38000) · T10 penalties (50000)
"""
import skia

from engine import (BigText, Card, Print, Counter, DotField, Film, GeoMap, HILITE, INK, Item, MapPin, PenMark, RED,
                    Route, Stamp, WHITE, draw_text, ease_in_out, ease_out_cubic, paint, ramp)

CREAM = (246, 243, 236)
SLATE_DK = (22, 30, 38)
TILE_RED = (78, 30, 28)
SLOT, PITCH = 900, 960


# ---------------------------------------------------------------- custom items
class YearStrip(Item):
    """Ten year boxes in a row. Boxes 1-5 appear first (or all ten with full=True); `ticks` fill boxes 1..n;
    the SETTLEMENT goal sits under box 5, is struck through at `strike_t`, boxes 6-10 draw on at `extend_t`
    and the goal reappears under box 10 (or slides there over `move_dur` when move_dur > 0)."""
    z = 20

    def __init__(self, x0, y, t_in, ticks=(), goal_t=None, strike_t=None, extend_t=None, full=False,
                 move_t=None, move_dur=0.0, t_out=None, sfx=True):
        super().__init__(t_in, t_out, None, sfx)
        self.x0, self.y, self.ticks, self.goal_t, self.strike_t = x0, y, list(ticks), goal_t, strike_t
        self.extend_t, self.full, self.move_t, self.move_dur = extend_t, full, move_t, move_dur

    def cx(self, i):
        return self.x0 + i * PITCH

    def bounds(self, res):
        return skia.Rect.MakeLTRB(self.x0 - 800, self.y - 900, self.cx(9) + 800, self.y + 1200)

    def cues(self):
        c = [("pop", self.t_in, 0.6, {})]
        c += [("tick", t, 0.7, {}) for t in self.ticks]
        if self.extend_t:
            c.append(("whoosh", self.extend_t, 0.7, {}))
        return c

    def appear(self, i):
        if i < 5 or self.full:
            return self.t_in + 0.07 * i
        return None if self.extend_t is None else self.extend_t + 0.11 * (i - 5)

    def draw(self, c, res, t):
        fa = self.fade(t)
        for i in range(10):
            ta = self.appear(i)
            if ta is None or t < ta:
                continue
            u = ease_out_cubic(ramp(t, ta, 0.35)); a = u * fa
            x, y = self.cx(i), self.y + (1 - u) * 90
            r = skia.Rect.MakeXYWH(x - SLOT / 2, y - SLOT / 2, SLOT, SLOT)
            rr = skia.RRect.MakeRectXY(r, 40, 40)
            ticked = i < len(self.ticks) and t >= self.ticks[i]
            tu = ramp(t, self.ticks[i], 0.25) if ticked else 0.0
            c.drawRRect(rr, paint(SLATE_DK, 0.75 * a))
            if tu > 0:
                c.drawRRect(rr, paint(HILITE, 0.95 * a * tu))
            c.drawRRect(rr, paint(CREAM, 0.85 * a, stroke=14))
            col = INK if tu > 0.5 else CREAM
            draw_text(c, res, "YEAR", x, y - 190, 110, "cond", col, a * 0.85, 0.12, "center")
            draw_text(c, res, str(i + 1), x, y + 230, 430, "cond", col, a, 0.02, "center")
        if self.goal_t is None or t < self.goal_t:
            return
        # the goal label: under box 5, struck, then under box 10 (jump or slide)
        ga = ramp(t, self.goal_t, 0.4) * fa
        if self.move_t is not None and self.move_dur > 0:
            m = ease_in_out(ramp(t, self.move_t, self.move_dur))
            self._goal(c, res, self.cx(4) + m * (self.cx(9) - self.cx(4)), ga, glow=True)
            return
        self._goal(c, res, self.cx(4), ga, glow=self.strike_t is None or t < self.strike_t)
        if self.strike_t is not None and t >= self.strike_t:
            su = ease_out_cubic(ramp(t, self.strike_t, 0.25))
            yy = self.y + 780
            c.drawLine(self.cx(4) - 560, yy, self.cx(4) - 560 + 1120 * su, yy - 30, paint(RED, 0.95 * fa, stroke=46))
        if self.extend_t is not None and t >= self.extend_t + 0.6:
            self._goal(c, res, self.cx(9), ramp(t, self.extend_t + 0.6, 0.4) * fa, glow=True)

    def _goal(self, c, res, x, a, glow):
        yy = self.y + 700
        if glow:
            c.drawCircle(x, self.y, 700, paint(HILITE, 0.16 * a, blur=160))
        c.drawLine(x, self.y + SLOT / 2 + 20, x, yy - 150, paint(HILITE if glow else CREAM, a, stroke=16))
        draw_text(c, res, "SETTLEMENT", x, yy + 70, 210, "cond", HILITE if glow else CREAM, a, 0.06, "center")


class Bars(Item):
    """A bar chart drawn on: each bar (value, label, t_in) grows up from a shared baseline, its number rolling."""
    z = 18

    def __init__(self, x0, base_y, bars, scale, width=1400, pitch=2000, title=None, t_in=0.0, rgb=CREAM, hi=None,
                 t_out=None, sfx=True):
        super().__init__(t_in, t_out, None, sfx)
        self.x0, self.base, self.bars, self.scale, self.w, self.pitch = x0, base_y, bars, scale, width, pitch
        self.title, self.rgb, self.hi = title, rgb, hi or {}

    def bounds(self, res):
        top = self.base - max(b[0] for b in self.bars) * self.scale - 900
        return skia.Rect.MakeLTRB(self.x0 - 1500, top, self.x0 + len(self.bars) * self.pitch + 800, self.base + 900)

    def cues(self):
        return [("ticks", b[2], 0.5, {}) for b in self.bars]

    def draw(self, c, res, t):
        fa = self.fade(t)
        a0 = ramp(t, self.t_in, 0.4) * fa
        if a0 <= 0:
            return
        span = (len(self.bars) - 1) * self.pitch
        lu = ease_out_cubic(ramp(t, self.t_in, 0.6))
        c.drawLine(self.x0 - self.w * 0.8, self.base, self.x0 - self.w * 0.8 + (span + self.w * 1.6) * lu, self.base,
                   paint(CREAM, 0.8 * a0, stroke=12))
        if self.title:
            draw_text(c, res, self.title, self.x0 + span / 2, self.base + 520, 200, "cond", CREAM, 0.9 * a0, 0.1, "center")
        for i, (v, label, tb) in enumerate(self.bars):
            if t < tb:
                continue
            u = ease_out_cubic(ramp(t, tb, 1.1)); a = ramp(t, tb, 0.2) * fa
            x = self.x0 + i * self.pitch
            h = v * self.scale * u
            col = self.hi.get(i, self.rgb)
            c.drawRect(skia.Rect.MakeXYWH(x - self.w / 2, self.base - h, self.w, h), paint(col, 0.92 * a))
            draw_text(c, res, f"{int(round(v * u)):,}", x, self.base - h - 90, 330, "cond", WHITE, a, 0.02, "center")
            draw_text(c, res, label, x, self.base + 230, 150, "cond", CREAM, 0.85 * a, 0.08, "center")


def dots_grid(x0, y0, cols, rows, step, jitter=0.0, skyline=None):
    pts = []
    for cx in range(cols):
        hmax = rows if skyline is None else skyline[cx % len(skyline)]
        for ry in range(hmax):
            pts.append((x0 + cx * step, y0 - ry * step))
    return pts


# ---------------------------------------------------------------- the film
def build_film(doc):
    L, E, W = doc.L, doc.E, doc.W
    film = Film(doc.duration, fps=30, look="slate")
    keys = []                                                   # (t, x, y, zoom, rot, radius, strength)

    def S(t, x, y, z, rot=0.0, radius=None, strength=0.55):
        keys.append((t, x, y, z, rot, radius or 1600 / z, strength))

    # ============ T01 cold open: the map, life in the UK, the five-year strip, "make that ten" ============
    MX, MY = -9500, 0
    uk = film.add(GeoMap(doc.map("uk"), 30000, origin=(MX, MY)))
    lx, ly = uk.place("London")
    film.add(MapPin(lx, ly, "LONDON", W(1, "UK") - 0.15, label_size=170, size=2.2))
    for k, (title, word) in enumerate((("WORK", "working"), ("TAXES", "taxes"), ("WEATHER", "weather"))):
        film.add(Card(-4700, -1500 + k * 1500, 2300, 1150, W(2, word) - 0.1, title=title, accent=HILITE, title_size=330))
    film.add(Stamp("QUALIFIED", -4600, 1550, size=190, rot=-9, t_in=W(3, "qualification")))

    CX0 = 2400 - 4.5 * PITCH                                   # strip centred on x=2400 (all ten boxes)
    strip = film.add(YearStrip(CX0, 0, L(4) - 0.5, ticks=[L(4) + 0.12 + 0.17 * i for i in range(4)],
                               goal_t=W(5, "stay") - 0.2, strike_t=W(7, "Actually") + 0.1, extend_t=W(7, "make") - 0.1))
    film.add(Stamp("10 YEARS", strip.cx(9), -40, size=230, rot=-10, t_in=W(7, "ten")))

    film.add(Print("ai01_arrival", MX, MY - 5600, 5000, rot=-1.5, t_in=-1, pin=True))
    S(0.0, MX, MY - 5500, 0.62, -0.8, strength=0.3)
    S(L(1) + 1.2, MX + 200, MY - 5400, 0.7, -0.5, strength=0.3)
    S(W(1, "UK") + 0.3, lx - 300, ly - 400, 0.62, -0.3)
    S(L(2) + 0.4, -6300, 0, 0.5, 0.4)
    S(E(2) - 0.2, -5300, 100, 0.56, 0.2)
    S(W(3, "qualification") + 0.3, -4700, 1350, 0.82, -0.5)
    S(E(3), -4700, 1250, 0.86, -0.3)
    S(L(4) + 0.35, strip.cx(2), 150, 0.6, 0.3)
    S(E(4), strip.cx(2), 200, 0.64, 0.2)
    S(W(5, "stay") + 0.2, strip.cx(4) - 300, 400, 0.72, -0.3)
    S(E(5), strip.cx(4) - 200, 430, 0.8, -0.2)
    S(E(6), strip.cx(4), 480, 0.98, 0.2)                       # slow push on the goal: "and then the government says..."
    S(W(7, "make") + 0.1, strip.cx(4) + 600, 300, 0.7, 0.0)
    S(W(7, "ten") + 0.3, strip.cx(6), 300, 0.4, -0.4)          # the strip stretches; pull back to see all ten

    # ============ T02 title + the three questions ============
    TX, TY = 2400, -6600
    film.add(BigText("MAKE THAT TEN", TX, TY, 950, L(9) + 0.4, hit=0.8, rules=True))
    film.add(BigText("THE UK'S NEW SETTLEMENT RULES", TX, TY + 650, 230, L(10) - 0.1, rgb=HILITE, grunge=False))
    for k, (title, word) in enumerate((("WHY?", "Why"), ("WHAT PUSHED IT?", "pushed"), ("WHO WINS, WHO LOSES?", "wins"))):
        film.add(Card(TX - 3900 + 3900 * k, -3300, 3600, 1250, W(11, word) - 0.1, title=title, accent=RED, title_size=215))
    S(E(7) + 0.4, strip.cx(7), 100, 0.46, -0.3)
    S(E(8) - 0.2, strip.cx(8), 0, 0.5, -0.2)
    S(L(9) + 0.7, TX, TY - 200, 0.5, 0.3)
    S(E(9), TX, TY - 100, 0.54, 0.2)
    S(L(10) + 0.4, TX, -4600, 0.42, 0.0, strength=0.3)
    S(W(11, "Why") + 0.3, TX - 3200, -3400, 0.66, -0.4)
    S(W(11, "pushed") + 0.3, TX, -3400, 0.66, 0.2)
    S(W(11, "wins") + 0.3, TX + 3200, -3400, 0.66, 0.4)
    S(E(11) + 0.2, TX + 3300, -3400, 0.7, 0.2)
    film.add(Print("ai02_tea", 7500, -5900, 2600, rot=3, t_in=L(12) - 0.2))
    S(L(12) + 0.4, 7500, -5900, 0.78, 0.6)
    S(E(12) + 0.2, 7600, -5900, 0.84, 0.4)

    # ============ T03 Brexit: 2020, points-based system, CONTROL ============
    BX, BY = 13000, -6000
    film.add(Route((BX - 3200, BY + 2300), (BX + 9800, BY + 2300), L(13) + 0.1, dur=1.6, bend=0.0, width=14))
    film.add(BigText("REWIND", BX - 1700, BY - 1100, 300, L(13) + 0.2, rgb=HILITE, grunge=False, type_on=0.5, t_out=W(14, "twenty")))
    film.add(BigText("2020", BX - 1700, BY + 300, 1100, W(14, "twenty") - 0.1, hit=0.7))
    film.add(BigText("BREXIT", BX - 1700, BY + 1050, 360, W(14, "leaves"), rgb=INK, bar=HILITE, bar_h=0.92, grunge=False, shadow=False))
    film.add(Card(BX + 2300, BY + 150, 3900, 1900, L(15) + 0.2, title="POINTS-BASED SYSTEM",
                  lines=["EU free movement: closed", "New rules from 1 Jan 2021"], accent=HILITE, title_size=240, body_size=160))
    film.add(BigText("CONTROL", BX + 6300, BY + 700, 1000, W(16, "control") - 0.05, rgb=INK, bar=HILITE, bar_h=0.92, hit=0.8, shadow=False))
    film.add(Print("r05_dover", BX - 1700, BY - 3000, 3400, rot=-2, t_in=L(13) + 0.1, label="DOVER, 2020", label_t=W(14, "leaves")))
    S(L(13) + 0.6, BX - 1700, BY - 2400, 0.55, -0.3)
    S(W(14, "twenty") + 0.3, BX - 1700, BY + 500, 0.75, -0.4)
    S(E(14), BX - 1500, BY + 600, 0.72, -0.2)
    S(L(15) + 0.5, BX + 2100, BY + 200, 0.74, 0.3)
    S(E(15), BX + 2300, BY + 250, 0.7, 0.2)
    S(W(16, "control") + 0.25, BX + 6300, BY + 400, 0.68, -0.3)
    S(E(16), BX + 6300, BY + 450, 0.72, -0.2)

    # ============ T04 the boom: 944,000 ============
    CX, CY = 26500, -6000
    base = CY + 2300
    film.add(BigText("NET MIGRATION", CX - 1800, CY - 2300, 380, L(17) + 0.6, grunge=False))
    film.add(Bars(CX - 1800, base, [(944000, "YEAR TO MARCH 2023", L(18) + 0.3)], 3300 / 944000,
                  title=None, t_in=L(17) + 0.4, hi={0: HILITE}))
    sky = [3, 5, 8, 4, 10, 6, 13, 7, 4, 9, 5, 11, 6, 3, 8]
    film.add(DotField(dots_grid(CX + 300, base - 60, 30, 0, 125, skyline=[s for s in sky for _ in (0, 1)]),
                      L(20) + 0.2, E(20) - 0.2, rgb=CREAM, r=44))
    for k, (key, title, word) in enumerate((("ai03_care", "CARE", "hospitals"), ("ai04_students", "STUDY", "Students"),
                                            ("ai05_family", "FAMILY", "Families"))):
        film.add(Print(key, CX - 3100 + 3100 * k, CY + 3300, 2800, rot=(-2, 1.5, -1)[k], t_in=W(21, word) - 0.15,
                       label=title, label_t=W(21, word) + 0.2))
    film.add(BigText("“BORISWAVE”", CX + 2400, CY - 1500, 700, W(22, "Boris") - 0.1, rgb=WHITE, bar=RED, bar_h=0.92, hit=0.6))
    S(L(17) + 0.5, CX - 1800, CY - 700, 0.5, 0.3)
    S(L(18) + 0.8, CX - 1800, CY - 600, 0.56, -0.3)
    S(E(18), CX - 1700, CY - 900, 0.6, -0.2)
    S(W(19, "nine") + 0.3, CX - 1800, CY - 1300, 0.72, 0.3)
    S(E(19), CX - 1700, CY - 1200, 0.76, 0.2)
    S(L(20) + 0.5, CX + 1600, CY + 1300, 0.6, -0.2)
    S(E(20), CX + 1700, CY + 1200, 0.62, -0.1)
    S(W(21, "hospitals") + 0.3, CX - 1800, CY + 3200, 0.6, 0.3)
    S(W(21, "Families") + 0.3, CX + 1500, CY + 3200, 0.6, 0.2)
    S(W(22, "Boris") + 0.3, CX + 2400, CY - 1800, 0.68, -0.4)
    S(E(22), CX + 2400, CY - 1700, 0.72, -0.2)

    # ============ T05 the queue: five years, 2021-23 -> 2026, 1.6 million ============
    QX, QY = 15000, 0
    film.add(BigText("THE OLD RULE", QX, QY - 1900, 300, L(23) + 0.3, rgb=HILITE, grunge=False))
    film.add(BigText("5 YEARS", QX, QY - 700, 1000, W(24, "five") - 0.1, hit=0.6))
    yrs = [(QX - 2600, "2021", 0), (QX, "2022", 1), (QX + 2600, "2023", 2)]
    for x, y_txt, n in yrs:
        film.add(BigText(y_txt, x, QY + 900, 560, W(25, "twenty", nth=n * 2) - 0.05))
    film.add(BigText("2026", QX, QY + 3000, 760, W(26, "twenty") - 0.1, rgb=INK, bar=HILITE, bar_h=0.92, hit=0.7, shadow=False))
    for x, _, n in yrs:
        film.add(Route((x, QY + 1050), (QX + (x - QX) * 0.25, QY + 2250), L(26) + 0.05 + 0.12 * n, dur=0.7, bend=0.12, width=14))
    RX = 26500
    film.add(BigText("HOME OFFICE ESTIMATE", RX, QY - 900, 260, L(27) + 0.2, rgb=HILITE, grunge=False))
    film.add(Counter(RX, QY + 500, 1000, 1_600_000, W(28, "One") - 0.1, dur=1.6, caption="ELIGIBLE FOR SETTLEMENT BY 2030"))
    film.add(Print("r04_home_office", RX + 4700, QY - 100, 2300, rot=2, t_in=L(27) + 0.05, label="HOME OFFICE", label_t=L(27) + 0.5))
    film.add(Print("ai06_queue", RX - 3800, QY + 2700, 3800, rot=-1.5, t_in=L(29) - 0.1))
    S(L(23) + 0.3, QX, QY - 1000, 0.6, 0.3)
    S(W(24, "five") + 0.3, QX, QY - 900, 0.72, 0.2)
    S(E(24), QX, QY - 600, 0.66, 0.0)
    S(W(25, "twenty") + 0.3, QX - 600, QY + 500, 0.56, -0.3)
    S(E(25), QX + 600, QY + 600, 0.55, -0.1)
    S(W(26, "twenty") + 0.3, QX, QY + 2300, 0.62, 0.3)
    S(L(27) + 0.6, RX + 2400, QY + 400, 0.55, -0.2)
    S(W(28, "One") + 0.4, RX, QY + 200, 0.62, 0.3)
    S(E(28), RX, QY + 300, 0.66, 0.2)
    S(L(29) + 0.4, RX - 3700, QY + 2600, 0.66, -0.3)
    S(E(29), RX - 3500, QY + 2500, 0.7, -0.2)

    # ============ T06 why it matters: ILR -> citizenship; contributing?; fraud ============
    WX, WY = 38000, 0
    film.add(Card(WX - 2300, WY - 1500, 3200, 1600, L(30) + 0.5, title="PASSPORT", lines=["Indefinite leave to remain"],
                  rgb=(34, 52, 86), text_rgb=CREAM, accent=HILITE, title_size=300, body_size=150))
    film.add(Stamp("SETTLED", WX - 2000, WY - 1300, size=200, rot=-11, t_in=W(31, "stamp")))
    film.add(Route((WX - 500, WY - 1500), (WX + 600, WY - 1500), W(31, "path") - 0.2, dur=0.6, bend=0.25, width=16, rgb=HILITE))
    film.add(Card(WX + 2400, WY - 1500, 3400, 1600, W(31, "British") - 0.2, title="BRITISH", lines=["CITIZENSHIP"],
                  accent=HILITE, title_size=330, body_size=260))
    film.add(BigText("SETTLING IN?", WX - 2000, WY + 900, 520, W(32, "settling") - 0.1))
    film.add(BigText("CONTRIBUTING?", WX + 2300, WY + 900, 520, W(32, "contributing") - 0.1))
    film.add(Print("r01_mahmood", WX - 3000, WY + 3300, 1500, rot=-2, t_in=W(34, "Shabana") - 0.2,
                   label="SHABANA MAHMOOD · HOME SECRETARY", label_t=W(34, "Shabana") + 0.3))
    film.add(Print("ai07_door", WX + 6000, WY + 3300, 2500, rot=1.5, t_in=L(35) + 0.2))
    film.add(Card(WX + 2400, WY + 3000, 3800, 1100, W(34, "care") - 0.3, title="CARE WORKER VISAS", accent=HILITE, title_size=250))
    film.add(Stamp("FRAUD CONCERNS", WX + 2400, WY + 3050, size=150, rot=-7, t_in=W(34, "visas") + 0.15))
    film.add(PenMark("ellipse", WX + 2300, WY + 3000, 3900, 1600, t_in=W(35, "open") - 0.4, dur=0.7, width=26, rgb=HILITE))
    S(L(30) + 0.4, WX, WY - 600, 0.48, 0.0, strength=0.3)
    S(W(31, "stamp") + 0.3, WX - 2100, WY - 1400, 0.76, -0.4)
    S(W(31, "path") + 0.3, WX + 1500, WY - 1500, 0.66, 0.2)
    S(E(31), WX + 2300, WY - 1400, 0.72, 0.3)
    S(W(32, "settling") + 0.3, WX - 1000, WY + 600, 0.64, -0.2)
    S(E(32), WX + 1000, WY + 700, 0.62, 0.0)
    S(W(34, "Shabana") + 0.3, WX - 2700, WY + 3400, 0.7, -0.2)
    S(W(34, "care") + 0.2, WX + 2000, WY + 3100, 0.66, 0.3)
    S(L(35) + 0.6, WX + 5600, WY + 3300, 0.72, 0.3)
    S(E(35), WX + 5700, WY + 3300, 0.76, 0.2)

    # ============ T07 politics ============
    PX, PY = 38000, -6000
    film.add(BigText("MEANWHILE, IN THE POLLS", PX, PY - 2700, 380, L(36) + 0.3, grunge=False))
    film.add(Print("r03_westminster", PX, PY - 4400, 4600, rot=-1, t_in=L(36) - 0.3))
    film.add(Print("r02_farage", PX - 2900, PY - 500, 1700, rot=2, t_in=W(37, "Nigel") - 0.2,
                   label="NIGEL FARAGE · REFORM UK", label_t=W(37, "Nigel") + 0.3))
    film.add(BigText("RISING IN THE POLLS", PX + 2500, PY - 1500, 300, W(37, "rising") - 0.1, rgb=HILITE, grunge=False))
    film.add(PenMark("arrow", PX + 2500, PY - 400, 3400, 700, t_in=W(37, "rising"), dur=0.8, width=34, rot=-14, rgb=HILITE))
    film.add(BigText("POLICY", PX - 2200, PY + 1900, 700, L(38) + 0.3))
    film.add(PenMark("strike", PX - 2200, PY + 1650, 2600, 120, t_in=W(38, "political") - 0.5, dur=0.3, width=40, rgb=RED))
    film.add(BigText("POLITICS", PX + 2300, PY + 1900, 700, W(38, "political") - 0.05, rgb=WHITE, bar=RED, bar_h=0.92, hit=0.6))
    S(L(36) + 0.5, PX, PY - 3800, 0.55, -0.2)
    S(W(37, "Nigel") + 0.3, PX - 2400, PY - 400, 0.68, -0.3)
    S(W(37, "rising") + 0.3, PX + 1800, PY - 800, 0.6, 0.2)
    S(E(37), PX + 2000, PY - 700, 0.62, 0.1)
    S(L(38) + 0.5, PX - 2000, PY + 1500, 0.66, -0.2)
    S(W(38, "political") + 0.3, PX + 1600, PY + 1500, 0.66, 0.3)

    # ============ T08 earned settlement ============
    EX, EY = 50000, -6000
    film.add(BigText("THE ANSWER?", EX, EY - 1400, 420, L(39) + 0.2, grunge=False, t_out=W(40, "earned")))
    film.add(BigText("EARNED SETTLEMENT", EX, EY, 820, W(40, "earned") - 0.1, rgb=INK, bar=HILITE, bar_h=0.92, hit=0.8, shadow=False))
    film.add(Stamp("NOT AUTOMATIC", EX - 2200, EY + 1400, size=230, rot=-6, t_in=W(41, "automatic")))
    film.add(PenMark("underline", EX - 2300, EY + 220, 3300, 60, t_in=W(41, "earned") - 0.1, dur=0.5, width=40, rgb=RED))
    film.add(BigText("SHABANA MAHMOOD, HOME SECRETARY", EX + 1800, EY + 1500, 200, L(41) + 0.2, rgb=CREAM, grunge=False))
    S(L(39) + 0.6, EX, EY - 900, 0.6, 0.3)
    S(W(40, "earned") + 0.3, EX, EY - 300, 0.6, -0.2)
    S(W(41, "automatic") + 0.2, EX, EY + 500, 0.5, 0.2)
    S(E(41), EX, EY + 500, 0.52, 0.0)

    # ============ T09 the levels ============
    VX, VY = 50000, 0
    film.add(BigText("SELECT YOUR LEVEL", VX, VY - 1900, 420, L(42) + 0.4, type_on=0.8, grunge=False))
    tiles = [(VX - 4500, "10 YEARS", ["LEVEL 10", "Everyone starts here"], W(43, "Ten") - 0.1),
             (VX - 1500, "5 YEARS", ["Earn £50,000+"], W(45, "fifty") - 0.1),
             (VX + 1500, "3 YEARS", ["Earn £125,000+"], W(46, "hundred") - 0.1),
             (VX + 4500, "5 YEARS", ["Care workers", "£25,000+, visa rules kept"], W(48, "Care") - 0.1)]
    for x, title, lines, ti in tiles:
        film.add(Card(x, VY, 2700, 1900, ti, title=title, lines=lines, accent=HILITE, title_size=360, body_size=165))
    for k in range(3):
        film.add(Route((VX - 4500 + 3000 * k + 900, VY - 1050), (VX - 1500 + 3000 * k - 900, VY - 1050),
                       W(44, "shortcuts") - 0.1 + 0.15 * k, dur=0.5, bend=0.35, width=16, rgb=HILITE))
    film.add(Stamp("SPEED RUN", VX + 1500, VY + 500, size=200, rot=-10, t_in=W(47, "speed")))
    film.add(BigText("SPECIAL PASS", VX + 4500, VY - 1300, 260, W(48, "pass") - 0.1, rgb=INK, bar=HILITE, bar_h=0.92, grunge=False, shadow=False))
    S(L(42) + 0.4, VX, VY - 800, 0.5, -0.2)
    S(W(43, "Ten") + 0.3, VX - 4400, VY - 100, 0.78, -0.3)
    S(L(44) + 0.4, VX - 3000, VY - 300, 0.62, 0.0)
    S(W(45, "fifty") + 0.3, VX - 1500, VY, 0.78, 0.3)
    S(W(46, "hundred") + 0.3, VX + 1500, VY, 0.78, -0.2)
    S(W(47, "speed") + 0.3, VX + 1500, VY + 300, 0.82, -0.4)
    S(W(48, "Care") + 0.3, VX + 4400, VY - 200, 0.74, 0.3)
    S(E(49), VX + 4400, VY - 100, 0.8, 0.2)

    # ============ T10 penalties ============
    NX, NY = 50000, 7000
    film.add(BigText("PENALTIES", NX, NY - 2000, 560, L(50) + 0.2, rgb=WHITE, bar=RED, bar_h=0.92, hit=0.5))
    film.add(Card(NX - 2300, NY, 3800, 2000, W(51, "refugees") - 0.15, title="20 YEARS", lines=["Most refugees", "10 if they work or study"],
                  rgb=TILE_RED, text_rgb=CREAM, accent=RED, title_size=380, body_size=170))
    film.add(Card(NX + 2300, NY, 3800, 2000, W(52, "illegally") - 0.15, title="UP TO 30", lines=["Illegal arrivals", "e.g. small boats"],
                  rgb=TILE_RED, text_rgb=CREAM, accent=RED, title_size=380, body_size=170))
    film.add(PenMark("ellipse", NX + 1800, NY - 470, 2600, 760, t_in=W(52, "thirty") - 0.1, dur=0.5, width=28, rgb=HILITE))
    S(L(50) + 0.4, NX, NY - 1600, 0.6, 0.3, strength=0.65)
    S(W(51, "refugees") + 0.3, NX - 2300, NY, 0.76, -0.3, strength=0.65)
    S(W(52, "illegally") + 0.3, NX + 2300, NY, 0.76, 0.3, strength=0.65)
    S(E(52), NX + 2200, NY - 200, 0.8, 0.2, strength=0.65)

    # ============ T11 the finish line moves ============
    AX, AY = 38000, 7000
    strip2 = film.add(YearStrip(AX - 4.5 * PITCH, AY, L(53) - 0.6, ticks=[L(53) - 0.4 + 0.1 * i for i in range(4)], full=True,
                                goal_t=L(53) - 0.3, move_t=W(55, "quietly"), move_dur=1.6))
    film.add(BigText("ALREADY HERE", AX, AY - 1500, 520, W(54, "already") - 0.1, rgb=INK, bar=HILITE, bar_h=0.92, grunge=False, shadow=False))
    film.add(BigText("5-YEAR PROMISE", strip2.cx(4), AY + 1600, 230, W(55, "promise") - 0.2, rgb=CREAM, grunge=False, t_out=W(55, "quietly")))
    film.add(PenMark("arrow", (strip2.cx(4) + strip2.cx(9)) / 2, AY + 1750, 4400, 500, t_in=W(55, "quietly") + 0.2, dur=1.2, width=30, rgb=RED))
    S(L(53) + 0.4, AX, AY + 100, 0.42, -0.3)
    S(W(54, "already") + 0.3, AX, AY - 700, 0.56, 0.2)
    S(W(55, "promise") + 0.2, strip2.cx(4), AY + 600, 0.66, -0.2)
    S(W(55, "quietly") + 1.6, strip2.cx(8), AY + 600, 0.6, 0.3)
    film.add(Print("ai08_finish", AX, AY + 3700, 3800, rot=-1, t_in=L(56) - 0.2))
    S(L(56) + 0.5, AX, AY + 3400, 0.6, 0.0)
    S(E(56), AX - 200, AY + 3500, 0.64, -0.2)

    # ============ T12 the rush ============
    GX, GY = 26500, 7000
    film.add(BigText("THE RUSH", GX, GY - 2300, 420, L(57) + 0.2, rgb=HILITE, grunge=False))
    film.add(Counter(GX, GY - 200, 1000, 199_628, L(58) + 0.2, dur=W(58, "two") - L(58) + 0.4, caption="SETTLEMENT GRANTS · YEAR TO JUNE 2026"))
    film.add(PenMark("arrow", GX - 3000, GY - 1700, 2400, 700, t_in=L(58) + 0.3, dur=0.8, width=30, rot=-20, rgb=HILITE))
    film.add(Print("ai09_midnight", GX + 2600, GY + 2500, 2800, rot=2, t_in=L(59) + 0.1))
    film.add(Stamp("ENDS MIDNIGHT", GX + 2700, GY + 3100, size=230, rot=-8, t_in=W(59, "midnight")))
    S(L(57) + 0.4, GX, GY - 1300, 0.55, 0.2)
    S(L(58) + 0.6, GX, GY - 500, 0.66, -0.2)
    S(E(58), GX, GY - 400, 0.7, -0.1)
    S(L(59) + 0.6, GX + 2400, GY + 2500, 0.68, 0.3)
    S(E(59), GX + 2500, GY + 2600, 0.72, 0.2)

    # ============ T13 the drop ============
    DX, DY = 15000, 7000
    dbase = DY + 2000
    film.add(Bars(DX - 2600, dbase, [(944000, "YEAR TO MAR 2023", L(60) + 0.1), (204000, "YEAR TO JUN 2025", W(61, "dropped") - 0.1),
                                     (77000, "YEAR TO JUN 2026", W(62, "seventy") - 0.1)], 3600 / 944000, pitch=2600,
                  title="NET MIGRATION", t_in=L(60), hi={2: HILITE}))
    film.add(PenMark("ellipse", DX + 2600, dbase - 500, 2300, 1300, t_in=W(62, "lowest") - 0.1, dur=0.6, width=28, rgb=RED))
    film.add(BigText("LOWEST SINCE 1997*", DX + 2600, dbase - 1500, 300, W(62, "lowest"), rgb=HILITE, grunge=False))
    film.add(BigText("*EXCLUDING THE PANDEMIC", DX + 2600, dbase + 900, 150, W(62, "Covid") - 0.3, rgb=CREAM, grunge=False, shadow=False))
    film.add(BigText("WHY THE TOUGH NEW RULES?", DX, DY - 2900, 420, W(63, "tough") - 0.2, grunge=False))
    S(L(60) + 0.5, DX - 1300, DY + 200, 0.46, -0.2)
    S(W(61, "dropped") + 0.4, DX, DY + 300, 0.46, 0.2)
    S(W(62, "seventy") + 0.4, DX + 2400, dbase - 700, 0.72, 0.3)
    S(E(62), DX + 2400, dbase - 600, 0.74, 0.2)
    S(W(63, "tough") + 0.2, DX, DY - 700, 0.46, -0.2, strength=0.3)

    # ============ T14 the debate + dates ============
    GVX, GVY = 2400, 7000
    film.add(Card(GVX - 3700, GVY, 3300, 2000, W(64, "government") - 0.1, title="GOVERNMENT", lines=["About the future:", "settlement must be earned"],
                  accent=HILITE, title_size=300, body_size=165))
    film.add(Card(GVX, GVY, 3300, 2000, W(65, "Critics") - 0.1, title="CRITICS", lines=["Unfair on ordinary workers", "Easier for the wealthy"],
                  accent=RED, title_size=300, body_size=165))
    film.add(Card(GVX + 3700, GVY, 3300, 2000, W(66, "Reform") - 0.1, title="REFORM UK", lines=["Doesn't go far enough"],
                  accent=(90, 160, 200), title_size=300, body_size=165))
    film.add(Route((GVX - 4500, GVY + 2400), (GVX + 4500, GVY + 2400), L(67) + 0.1, dur=1.4, bend=0.0, width=14))
    for x, txt, word in ((GVX - 3600, "DEC 2026", "December"), (GVX, "2027", "seven"), (GVX + 3600, "2028", "eight")):
        film.add(BigText(txt, x, GVY + 3200, 460, W(67, word) - 0.15, rgb=INK if txt.startswith("DEC") else WHITE,
                         bar=HILITE if txt.startswith("DEC") else None, bar_h=0.92, grunge=False, shadow=not txt.startswith("DEC")))
    S(W(64, "government") + 0.3, GVX - 3600, GVY, 0.74, -0.3)
    S(E(64), GVX - 3500, GVY + 100, 0.76, -0.2)
    S(W(65, "Critics") + 0.3, GVX, GVY, 0.74, 0.2)
    S(E(65), GVX + 100, GVY + 100, 0.76, 0.1)
    S(W(66, "Reform") + 0.3, GVX + 3700, GVY, 0.74, 0.3)
    S(L(67) + 0.5, GVX - 2000, GVY + 2000, 0.5, -0.2)
    S(E(67), GVX + 2000, GVY + 2300, 0.52, 0.1)

    # ============ T15 close ============
    FX, FY = -9500, 7000
    film.add(BigText("WHAT DO YOU THINK?", FX, FY - 600, 640, L(71) - 0.2, hit=0.5))
    film.add(BigText("LIKE · SUBSCRIBE · SHARE", FX, FY + 900, 380, W(72, "like") - 0.1, rgb=INK, bar=HILITE, bar_h=0.92, grunge=False, shadow=False))
    WIDE = (20000, 500)
    S(L(68) + 0.9, *WIDE, 0.066, 0.0, radius=60000, strength=0.08)
    S(E(68) + 0.1, WIDE[0] - 400, WIDE[1], 0.068, 0.2, radius=60000, strength=0.08)
    S(W(69, "control") + 0.1, BX + 6300, BY + 400, 0.36, -0.3)
    S(E(69) + 0.1, BX + 6300, BY + 450, 0.4, -0.2)
    film.add(Print("ai10_home", strip.cx(5), 2900, 3400, rot=1.5, t_in=W(70, "built") - 0.3))
    S(W(70, "goalposts") + 0.2, strip.cx(8), 300, 0.48, 0.3)
    S(W(70, "built") + 0.2, strip.cx(5), 2600, 0.6, 0.2)
    S(E(70) + 0.2, strip.cx(5) + 100, 2700, 0.64, 0.1)
    S(L(71) + 0.6, FX, FY, 0.5, -0.2)
    S(W(72, "like") + 0.3, FX, FY + 300, 0.56, 0.0)
    S(E(72), FX, FY + 300, 0.58, 0.1)
    S(film.duration, FX, FY + 200, 0.5, 0.0, strength=0.4)
    # sound moments placed by hand
    film.cue("boom", L(9) + 0.4, 0.55)
    film.cue("riser", L(40) - 1.3, 0.45, dur=1.2)
    film.cue("riser", L(60) - 1.1, 0.35, dur=1.0)
    film.cue("clock", L(59), 0.5, dur=3)
    film.cue("boom", W(7, "ten"), 0.4)
    film.room_tone = [[0, L(6)], [E(7) + 0.3, film.duration]]
    emit_with_holds(film, keys)
    return film


def emit_with_holds(film, keys, gap=1.5):
    """Each key is where the camera LANDS. Hold near the previous key until just before the landing, so the
    camera never leaves early and sits on empty board waiting for the next hero to appear."""
    import math
    keys = sorted(keys)
    out = []
    for a, b in zip(keys, keys[1:]):
        out.append(a)
        dist = math.hypot(b[1] - a[1], b[2] - a[2]) * min(a[3], b[3]) + 1200 * abs(math.log(b[3] / a[3]))
        move = 0.75 if dist < 1500 else (1.0 if dist < 4000 else 1.25)
        if b[0] - a[0] > move + gap * 0.5:
            u = 0.08
            z = math.exp(math.log(a[3]) + u * (math.log(b[3]) - math.log(a[3])))
            out.append((b[0] - move, a[1] + u * (b[1] - a[1]), a[2] + u * (b[2] - a[2]), z, a[4] + u * (b[4] - a[4]),
                        a[5] + u * (b[5] - a[5]), a[6] + u * (b[6] - a[6])))
    out.append(keys[-1])
    for t, x, y, z, rot, rad, st in out:
        film.shot(t, x, y, z, rot, radius=rad, strength=st)
