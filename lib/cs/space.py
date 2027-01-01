"""cs space — the "space" theme's pixel scene: a black hole like the one in Interstellar and a cat in a space suit
going round it. Now and then the cat kicks the hole off the screen; it comes back a few seconds later.

Loaded by vibe.make_scene() only when the theme is on. Everything is a function of the clock, so a slow link that
skips frames never gets out of step. Colours are stepped and the disk turns slowly to keep a frame small over ssh.
"""
import math, random
from vibe import mix, mixh, rgb

# The cat, three sizes (near, middle, far side of the orbit), facing right. W suit, G suit shade, D glass, K coat,
# S stripe, L light fur, P pink, E eye, B pupil, O orange trim, C backpack
HELMET = [".WW.......WW.", ".WPW.....WPW.", ".WWWWWWWWWWW.", "WWDKKSKSKKDWW", "WDKKKKKKKKKDW", "WDKEBKKKEBKDW",
          "WDKEBKKKEBKDW", "WDKKLLPLLKKDW", "WWDKLLLLLKDWW", ".WWDDDDDDDWW.", "..GWWWWWWWG.."]
FLOAT = ["..CWWWWWWWC..", ".WWWWOOOWWWW.", "WW.WWWWWWW.WW", "GG.WWWWWWW.GG"]
CHEER = ["..CWWWWWWWC..", "..WWWOOOWWW..", "...WWWWWWW...", "...WWWWWWW..."]
LEGS = (["...GGG.GGG...", "...WWW.WWW...", "...OO...OO..."], ["...GGG.GGG...", "..WWW..WWW...", "..OO....OO..."],
        ["...GGG.GGG...", "...WWW..WWW..", "....OO...OO.."])
KICK = ["..CWWWWWWWC.....", "WWWWWOOOWWWW....", "GG.WWWWWWWWGG...", "...WWWWWWWWWWWOO", "...GGGGWWWWWWWOO", "...WWW........OO", "..OOO..........."]
TUCK = ["..CWWWWWWWC..", ".WWWWOOOWWW..", "WW.WWWWWWWGG.", "GG.WWWWWWW...", "..WWWWGGG....", "OOWWW.WWW.....", "OO....OO....."]
MIDDLE = [".W.....W.", "WPW...WPW", "WWWWWWWWW", "WKKSKSKKW", "WKBKKKBKW", "WKKLPLKKW", "WWDLLLDWW", ".WWWWWWW.", "CWWWOWWWC",
          "WWWWWWWWW", "..GW.WG..", "..OO.OO.."]
MID_KICK = MIDDLE[:9] + ["WWWWWWWWWWOO", "..GWWWWWWWOO", "..OO........"]
FAR = ["W.....W", "WWWWWWW", "WKBKBKW", "WKLPLKW", ".WWWWW.", ".WWOWW.", "..W.W.."]
BANG = ["RR", "RR", "RR", "..", "RR"]

LAP = 38.0  # seconds for one orbit
LEFT, RIGHT = math.radians(155), math.radians(25)  # where the cat leaves the orbit to kick, seen from the hole
HIT, GONE, BACK, KICK_LEN = .95, 2.4, 5.2, 7.2  # seconds into a kick: contact, out of sight, returning, over
STEPS = 11  # shades of glowing gas


def ease(f):
    f = max(0.0, min(1.0, f))
    return f * f * (3 - 2 * f)


class SpaceScene:
    def __init__(self, w, h, t, rain=True):
        self.w, self.h, self.H, self.t, self.intro = w, h, h * 2, t, not rain
        H, r = self.H, random.Random(11)
        self.cx, self.cy = w * (.8 if self.intro else .5), H * (.5 if self.intro else .46)
        self.R = max(3.5, min(w * .095, H * .165))
        self.small = H < 44 or w < 60  # no room for the big cat
        self.ax = min(w * .5 - 9, self.R * 4.6)
        self.ay = min(self.R * 1.25, H - self.cy - (8 if self.small else 11))
        # the hole's colours: black, ember, orange, amber, white hot
        ramp = ("#000000", "#3a1206", "#8f3a10", "#e07a24", "#ffc061", "#fff3d6")
        self.glow = []
        for i in range(STEPS + 1):
            f = i / STEPS * (len(ramp) - 1)
            k = min(int(f), len(ramp) - 2)
            self.glow.append(mix(ramp[k], ramp[k + 1], f - k))
        # the backdrop never changes, so it costs nothing after the first frame
        self.back = []
        for y in range(H):
            row = []
            for x in range(w):
                n = math.sin(x * .045 + y * .02) + math.sin(y * .09 - x * .023 + 1.7) + math.sin((x + y) * .031 + 4)
                v = max(0, int((n - .4) * 3)) / 6  # stepped haze
                row.append(mix(t["bg"], t["blue"] if x < w * .55 else t["violet"], .11 * v))
            self.back.append(row)
        self.stars = []
        for _ in range(max(12, w * H // 130)):
            x, y = r.randrange(w), r.randrange(H)
            tint = r.choice((t["fg"], t["fg"], t["fg"], t["pink"], t["amber"]))
            if r.random() < .25:
                self.stars.append((x, y, tint, r.random() * 6.3, .5 + r.random()))
            else:
                self.back[y][x] = mix(self.back[y][x], tint, r.choice((.18, .3, .5)))
        self.still = self.hole_pixels(1.0)
        # when the kicks start: alternating sides, a bit more than one lap apart
        self.theta0 = LEFT - 2 * math.pi * 4.0 / LAP
        self.now = 0.0

    # ------------------------------------------------ the hole
    def hole_pixels(self, scale):
        """[(dx, dy, kind, brightness, angle, ring)] around the centre. The far half of the disk is bent over and
        under the shadow by gravity, the near half crosses in front, and the side turning towards us is brighter."""
        R, out = self.R * scale, []
        ca, sa = math.cos(-.13), math.sin(-.13)
        reach = int(R * 3.7) + 1
        for dy in range(-int(R * 2.1) - 1, int(R * 2.1) + 2):
            for dx in range(-reach, reach + 1):
                x, y = (dx * ca - dy * sa) / R, (dx * sa + dy * ca) / R
                d = math.hypot(x, y)
                side = 1 - .28 * max(-1, min(1, x / 1.8))
                v = y / .135
                rho = math.hypot(x, v)
                b = 0.0
                if 1.25 < rho < 3.6 and (y > -.05 or d > 1):  # the disk, edge on
                    b = min(1, (rho - 1.25) * 3) * (1 - (rho - 1.25) / 2.35) ** .8 * 1.15
                if d >= 1:
                    top = .62 if y < 0 else .34  # the bent image: thick above, thin below
                    f = (d - 1.12) / top
                    if 0 <= f <= 1:
                        b = max(b, (1 - f) ** .8 * (.95 if y < 0 else .7))
                    if d < 1.14:  # the ring of light right at the edge
                        b = max(b, .95)
                    if b < .05 and d < 2.1:
                        b = max(b, .09 * (2.1 - d))
                elif b <= 0:
                    out.append((dx, dy, 0, 0, 0, 0))
                    continue
                if b > .03:
                    ang = math.atan2(v, x) if 1.25 < rho < 3.6 and abs(y) < .5 else math.atan2(y, x)
                    out.append((dx, dy, 1, b * side, ang, min(rho, 3.6) if abs(y) < .5 else d))
        return out

    def draw_hole(self, cv, now, x0, y0, scale, far_half=False):
        px = self.still if scale == 1 else self.hole_pixels(scale)
        turn = int(now) * .5 if scale == 1 else 0
        x0, y0 = int(round(x0)), int(round(y0))
        q = 1 if scale == 1 else 2  # fewer shades while it flies: it repaints completely every frame
        for dx, dy, kind, b, ang, ring in px:
            x, y = x0 + dx, y0 + dy
            if not (0 <= x < self.w and 0 <= y < self.H):
                continue
            if not kind:
                cv.put(x, y, (0, 0, 0))
                continue
            if scale == 1 and ring < 3.4:
                b *= 1 + .2 * math.sin(2 * ang + turn * 2 + ring * 4)
            lv = max(0, min(STEPS, int(b * STEPS / q + .5) * q))
            if lv <= 0:
                continue
            c = self.glow[lv]
            cv.put(x, y, mix(cv.get(x, y), c, (.3, .6, .85)[lv - 1]) if lv <= 3 else c)

    # ------------------------------------------------ the story
    def moment(self, now):
        """(orbit angle, seconds into a kick or None, side the cat kicks from: -1 left / 1 right, kick number)."""
        if self.intro:
            return LEFT, now + .35, -1, 0
        w = 2 * math.pi / LAP
        t, n, first = now, 0, 4.0
        if t < first:
            return self.theta0 + t * w, None, -1, 0
        t -= first
        gaps = ((RIGHT - LEFT) % (2 * math.pi) + 2 * math.pi, (LEFT - RIGHT) % (2 * math.pi) + 2 * math.pi)
        both = 2 * KICK_LEN + sum(gaps) / w
        n, t = int(t // both) * 2, t % both
        for start, side, gap in ((LEFT, -1, gaps[0]), (RIGHT, 1, gaps[1])):
            if t < KICK_LEN:
                return start, t, side, n
            t -= KICK_LEN
            if t < gap / w:
                return start + t * w, None, side, n
            t -= gap / w
            n += 1
        return LEFT, None, -1, n

    def hole_at(self, k, side, n):
        """(x, y, scale) or None while it is gone. Kicked away it shrinks into the distance and leaves the screen."""
        if k is None or k < HIT:
            return self.cx, self.cy, 1
        away = -side
        rise = (-.34, .2, -.1, -.5)[n % 4] * self.H
        if k < GONE:
            f = (k - HIT) / (GONE - HIT)
            scale = 1 - .6 * min(1, f * 1.5)
            x = self.cx + away * ((self.w - self.cx if away > 0 else self.cx) + self.R * 2) * f ** .9
            return x, self.cy + rise * f - self.H * .1 * math.sin(math.pi * f), scale
        if k < BACK:
            return None
        f = (k - BACK) / (KICK_LEN - .5 - BACK)  # from far away, growing, a little past its place and back
        if f >= 1:
            return self.cx, self.cy, 1
        g = ease(f)
        x = self.cx + away * self.w * .42 * (1 - g) ** 1.5 - away * 3 * math.sin(math.pi * g) * g
        return x, self.cy - self.H * .4 * (1 - g), max(.08, g ** 1.3 * .98)

    def orbit(self, a):
        return self.cx + self.ax * math.cos(a), self.cy + self.ay * math.sin(a)

    def cat_at(self, now, a, k, side):
        """(x, y centre, size 0 far - 2 near, pose, faces right)"""
        depth = math.sin(a)
        size = 2 if depth > .1 else 1 if depth > -.5 else 0
        if self.small:
            size = min(size, 1)
        x, y = self.orbit(a)
        bob = math.sin(now * .9) * 1.2
        if k is None:
            return x, y + bob, size, "float", depth < 0
        right = side < 0
        reach = self.R * .95 + ((8 if size == 2 else 6) if k >= .8 else 11)
        hx, hy = self.cx + side * reach, self.cy - (4 if size == 2 else 3)
        if k < .5:  # back off and crouch
            return x + side * 4 * ease(k / .5), y, size, "tuck", right
        if k < HIT:
            f = ease((k - .5) / (HIT - .5))
            return x + side * 4 + (hx - x - side * 4) * f, y + (hy - y) * f, size, "kick" if f > .6 else "tuck", right
        f = 0 if self.intro else ease((k - HIT - .5) / 2)  # every push pushes back: the cat drifts away from where the hole was
        pose = "kick" if k < HIT + .7 else "cheer" if k < 3.9 else "float"
        hop = -abs(math.sin((k - 1.6) * 5)) * 3 if pose == "cheer" else 0
        return hx + (x - hx) * f, hy + (y - hy) * f + hop, size, pose, right

    def draw_cat(self, cv, now, a, k, side):
        t = self.t
        x, y, size, pose, right = self.cat_at(now, a, k, side)
        dim = 0 if self.small and size else (.3, .12, 0)[size]
        coat = "#e8964a"
        col = {"W": "#eef3fa", "G": "#9fb0c8", "D": "#16233d", "K": coat, "S": "#b5642a", "L": "#ffe6c4", "P": "#ff9db0",
               "E": "#a9f5d0", "B": "#10131c", "O": t["orange"], "C": "#6b7c97", "R": t["amber"], "Y": t["pink"]}
        pal = {c: mix(v, t["bg"], dim) for c, v in col.items()}
        if size == 2:
            if pose == "kick":
                body = KICK
            elif pose == "tuck":
                body = TUCK
            else:
                body = (CHEER if pose == "cheer" else FLOAT) + LEGS[(0, 1, 0, 2)[int(now * (4 if pose == "cheer" else .8)) % 4]]
            rows, width = HELMET + body, 13
        elif size == 1:
            rows, width = MID_KICK if pose == "kick" else MIDDLE, 9
        else:
            rows, width = FAR, 7
        x0, y0 = int(round(x)) - width // 2, int(round(y)) - len(rows) // 2
        put = lambda i, j, c: cv.put(x0 + (i if right else width - 1 - i), y0 + j, pal[c])
        if size:  # tail in its own sleeve, tip bare
            n, hip = (8, 14) if size == 2 else (5, 9)
            for s in range(n):
                up = math.sin(now * 1.4 - s * .5) * s * .3 + s * s * .09
                for e in (0, 1) if size == 2 else (0,):
                    put((2 if size == 2 else 1) - s, hip + e - int(round(up)), "K" if s >= n - 2 else "G" if e else "W")
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    put(i, j, c)
        if size == 2:
            if pose == "cheer":
                for i in (-2, -1, 13, 14):
                    for j in range(8, 12):
                        put(i, j, "O" if j == 8 else "W")
                for i in (0, 1, 11, 12):
                    put(i, 12, "W")
            if pose == "cheer" or (now % 5.7 < .3 and pose == "float"):  # happy or blinking: eyes shut
                for i in (3, 4, 8, 9):
                    put(i, 5, "K")
                    put(i, 6, "B")
            put(2, 4, "G")  # a glint on the glass
        if k is not None and BACK - .2 < k < BACK + 1.1:  # "!" it is coming back
            for j, row in enumerate(BANG):
                for i, c in enumerate(row):
                    if c != ".":
                        cv.put(int(round(x)) + i, y0 - 7 + j, pal[c])
        if k is not None and .5 <= k < HIT:  # jetpack
            for i in range(1, 6):
                put(-i - 1, len(rows) // 2 + 1 + (i * 3 + int(now * 12)) % 3, "R" if i < 3 else "O")

    def impact(self, cv, k, side, n):
        """A flash where the boot lands, then sparks thinning out along the way the hole went."""
        f, t = k - HIT, self.t
        if not 0 <= f < 1.6:
            return
        x0, y0 = self.cx + side * self.R, self.cy
        if f < .3:
            d0 = 1 + int(f * 16)
            for i, j in ((1, 0), (1, 1), (-1, 1), (-1, 0), (-1, -1), (1, -1)):
                for d in range(d0, d0 + (3 if i and j else 5)):
                    cv.put(int(x0) + i * d, int(y0) + j * d, rgb(t["amber"] if i and j else "#ffffff"))
        r = random.Random(n)
        for _ in range(26):
            a, v = r.uniform(-.7, .7), r.uniform(10, 46)
            x, y = x0 - side * math.cos(a) * v * f, y0 + math.sin(a) * v * f
            x, y = int(x), int(y)
            cv.put(x, y, mix(mix(t["amber"], t["orange"], r.random()), cv.get(x, y), min(1, f / 1.6)))

    def comet(self, cv, now):
        """A shooting star now and then."""
        n, f = divmod(now + 6, 17)
        if f > 1.1 or self.intro:
            return
        r = random.Random(int(n))
        x, y = r.uniform(.1, .6) * self.w + f * 42, r.uniform(.03, .25) * self.H + f * 11
        for s in range(9):
            i, j = int(x - s), int(y - s * .26)
            cv.put(i, j, mix(cv.get(i, j), self.t["fg"], .9 - s * .1))

    # ------------------------------------------------ what run_scene / run_splash / the menu call
    def delay(self, now):
        a, k, side, n = self.moment(now)
        if k is not None and (k < GONE + .3 or k > BACK - .2):
            return .08
        return .14 if k is not None else .25

    def draw(self, cv, now, show_cat=True):
        t = self.t
        cv.txt.clear()
        for y in range(self.H):
            cv.px[y][:] = self.back[y]
        for x, y, tint, ph, sp in self.stars:
            b = math.sin(now * sp + ph)
            cv.put(x, y, mix(self.back[y][x], tint, .2 if b < -.3 else .5 if b < .5 else .9))
        self.comet(cv, now)
        a, k, side, n = self.moment(now)
        behind = k is None and math.sin(a) < 0
        if show_cat and behind:
            self.draw_cat(cv, now, a, k, side)
        at = self.hole_at(k, side, n)
        if at:
            self.draw_hole(cv, now, *at)
        if k is not None:
            self.impact(cv, k, side, n)
        if show_cat and not behind:
            self.draw_cat(cv, now, a, k, side)

    def step(self, now=0.0):
        pass
