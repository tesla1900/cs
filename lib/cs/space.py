"""cs space — the "space" theme's pixel scene: a black hole like the one in Interstellar and a cat in a space suit
going round it. Now and then something happens: the cat kicks the hole off the screen (it comes back), plays with it like
a ball, or falls in and comes back out in style.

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
BAT = ["..CWWWWWWWC.WOO", ".WWWWOOOWWWWWOO", "WW.WWWWWWW.....", "GG.WWWWWWW....."]
TUCK = ["..CWWWWWWWC..", ".WWWWOOOWWW..", "WW.WWWWWWWGG.", "GG.WWWWWWW...", "..WWWWGGG....", "OOWWW.WWW.....", "OO....OO....."]
MIDDLE = [".W.....W.", "WPW...WPW", "WWWWWWWWW", "WKKSKSKKW", "WKBKKKBKW", "WKKLPLKKW", "WWDLLLDWW", ".WWWWWWW.", "CWWWOWWWC",
          "WWWWWWWWW", "..GW.WG..", "..OO.OO.."]
MID_KICK = MIDDLE[:9] + ["WWWWWWWWWWOO", "..GWWWWWWWOO", "..OO........"]
FAR = ["W.....W", "WWWWWWW", "WKBKBKW", "WKLPLKW", ".WWWWW.", ".WWOWW.", "..W.W.."]
BANG = ["RR", "RR", "RR", "..", "RR"]

LAP = 38.0  # seconds for one orbit
LEFT, RIGHT = math.radians(155), math.radians(25)  # where the cat leaves the orbit to kick, seen from the hole
HIT, GONE, BACK, KICK_LEN = .95, 2.4, 5.2, 7.2  # seconds into a kick: contact, out of sight, returning, over
PLAY_LEN, BALL = 13.0, .45  # the hole shrinks to BALL while the cat plays with it
SWATS, HEADERS, PLAYED = 2.4, 6.6, 10.8  # seconds into playing: paw swats, bouncing it on the head, putting it back
FALL_LEN, GULP, RUMBLE, BURST, LAND = 13.4, 4.0, 5.6, 7.0, 10.6  # falling in; LAND = back at its place in the orbit
ACTS = {"kick": KICK_LEN, "play": PLAY_LEN, "fall": FALL_LEN}
RAINBOW = ("#ff5468", "#ff9d3f", "#ffe066", "#5cf0b5", "#5b94ff", "#a77bff")
STEPS = 11  # shades of glowing gas


def ease(f):
    f = max(0.0, min(1.0, f))
    return f * f * (3 - 2 * f)


class SpaceScene:
    def __init__(self, w, h, t, rain=True, first=None, seed=None):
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
        self.shapes = {}
        # acts alternate sides, most of half a lap apart; the first three are always one of each
        names = list(ACTS)
        i = names.index(first) if first in ACTS else 0
        self.order = names[i:] + names[:i]
        self.seed = random.randrange(1 << 30) if seed is None else seed
        self.at = (0, 1.0 if first else 4.0)  # number and start time of the act we are in or heading for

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

    def shape(self, scale):
        if scale == 1:
            return self.still
        key = round(scale, 2)
        if key not in self.shapes:
            if len(self.shapes) > 30:
                self.shapes.clear()
            self.shapes[key] = self.hole_pixels(key)
        return self.shapes[key]

    def draw_hole(self, cv, now, x0, y0, scale, boost=1.0):
        px = self.shape(scale)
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
            lv = max(0, min(STEPS, int(b * boost * STEPS / q + .5) * q))
            if lv <= 0:
                continue
            c = self.glow[lv]
            cv.put(x, y, mix(cv.get(x, y), c, (.3, .6, .85)[lv - 1]) if lv <= 3 else c)

    # ------------------------------------------------ the story
    def act(self, n):
        """What happens the nth time: one of each first, then anything but a repeat."""
        if n < 3:
            return self.order[n]
        last = self.order[2] if n == 3 else None
        pick = random.Random(self.seed + n).choice([a for a in ACTS if a != last])
        return pick

    def moment(self, now):
        """(orbit angle, act or None while just orbiting, seconds into it, side the cat is on: -1 left / 1 right, number)"""
        if self.intro:
            return LEFT, "kick", now + .35, -1, 0
        w = 2 * math.pi / LAP
        n, start = self.at
        if now < start and n:  # the clock went back (a fresh start)
            n, start = 0, 1.0 if start < 4 else 4.0
        while True:
            side, here, there = (1, RIGHT, LEFT) if n % 2 else (-1, LEFT, RIGHT)
            name = self.act(n)
            if now < start:
                return here - (start - now) * w, None, 0, side, n
            if now < start + ACTS[name]:
                self.at = (n, start)
                return here, name, now - start, side, n
            n, start = n + 1, start + ACTS[name] + ((there - here) % (2 * math.pi)) / w + LAP * (n >= 2)  # calmer after the first three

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
        """Orbiting (k None) or kicking: (x, y centre, size 0 far - 2 near, pose, faces right)"""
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

    def play(self, now, a, k, side):
        """The hole as a ball. Returns (hole x, y, scale), (cat x, y, size, pose, faces right), extras."""
        x, y = self.orbit(a)
        size, away = 1 if self.small else 2, -side
        gap = self.R * BALL + (8 if size == 2 else 6)  # cat centre to ball centre, touching
        cx, cy = self.cx + side * (gap + 1), self.cy  # where the cat stands to swat
        full, ball = (self.cx, self.cy, 1), (self.cx, self.cy, BALL)
        shrink = lambda f: 1 + (BALL - 1) * ease(f)
        if k < 1.3:
            f = ease(k / 1.3)
            return (*full[:2], shrink(k / 1.3)), (x + (cx + side * 5 - x) * f, y + (cy - y) * f, size, "float", side < 0), {}
        if k < SWATS:  # bottom wiggle, then the leap
            leap = ease((k - SWATS + .3) / .3)
            return ball, (cx + side * 5 * (1 - leap) + (int(k * 9) % 2 if leap <= 0 else 0), cy + 1, size, "tuck", side < 0), {"wide": 1}
        if k < HEADERS:  # three swats; it bounces off and comes rolling back
            beat = (HEADERS - SWATS) / 3
            i, f = divmod((k - SWATS) / beat, 1)
            d = math.sin(math.pi * f)
            bx = self.cx + away * d * (self.w * .5 - self.R * 2) * (.6, .8, .95)[int(i)]
            by = self.cy - abs(math.sin(math.pi * 2 * f)) * self.H * .16
            return (bx, by, BALL), (cx - side * 2 * (f < .25), cy - 2 * (f < .25), size, "bat" if f < .25 or f > .93 else "tuck", side < 0), {"wide": 1}
        head = self.cy + self.H * .1 + (9 if size == 2 else 6)  # cat centre while it heads the ball
        top = head - (9 if size == 2 else 6) - self.R * BALL * 1.1  # ball centre resting on its ears
        if k < PLAYED:
            n = 4
            i, f = divmod((k - HEADERS) / (PLAYED - HEADERS) * n, 1)
            sway = math.sin(k * 1.9) * 4
            up = 4 * f * (1 - f) * min(self.H * .3, top - self.R * BALL)
            g = ease((k - HEADERS) / .5)
            mx = self.cx + sway * g + (cx - self.cx) * (1 - g)
            squash = 2 if f < .12 or f > .94 else 0
            return (self.cx + sway * g, self.cy + (top - up - self.cy) * g, BALL), \
                (mx, cy + (head + squash - cy) * g, size, "cheer", side < 0), {"still": 1}
        f = ease((k - PLAYED) / (PLAY_LEN - .4 - PLAYED))  # let it grow again and drift back to the orbit
        sway = math.sin(PLAYED * 1.9) * 4
        return (self.cx + sway * (1 - f), top + (self.cy - top) * f, 1 if f >= 1 else shrink(1 - (k - PLAYED) / (PLAY_LEN - .4 - PLAYED))), \
            (self.cx + sway + (x - self.cx - sway) * f, head + (y - head) * f, size, "float", side < 0), {}

    def way_out(self, f, a, side):
        """The flight out of the hole: up and away on the far side, over the top, down to the cat's place."""
        x3, y3 = self.orbit(a)
        x1, x2, top = self.cx - side * self.ax * 1.9, self.cx + side * self.ax * 1.2, self.cy - self.H * .46
        g = 1 - f
        return (g ** 3 * self.cx + 3 * g * g * f * x1 + 3 * g * f * f * x2 + f ** 3 * x3,
                g ** 3 * self.cy + 3 * (g * g * f + g * f * f) * top + f ** 3 * y3)

    def fall(self, now, a, k, side):
        """Pulled in, stretched, gone; then the hole coughs the cat back out. Same answer as play()."""
        x, y = self.orbit(a)
        big = 1 if self.small else 2
        home = (self.cx, self.cy, 1)
        if k < 1.4:  # something is pulling
            f = ease(k / 1.4)
            return home, (x - side * 5 * f + int(k * 10) % 2 * (k > .5), y - 2 * f, big, "panic", side > 0), {"bang": k > .4, "wide": 1}
        if k < GULP:  # round and round, closer and closer, longer and thinner
            f = (k - 1.4) / (GULP - 1.4)
            turn = a - side * 2 * math.pi * 1.5 * f ** 1.4
            far = (1 - f) ** .9
            cx = self.cx + (self.ax - 5) * far * math.cos(turn)
            cy = self.cy + (self.ay * math.sin(turn) - 2) * far
            size = big if f < .4 else 1 if f < .75 else 0
            pull = max(0, (f - .3) / .7)
            return home, (cx, cy, size, "panic", math.sin(turn) < 0), \
                {"rot": int(f * 9), "sx": 1 + 1.3 * pull, "sy": 1 - .6 * pull, "behind": math.sin(turn) < 0 and f < .8, "wide": 1}
        if k < BURST:
            gulp = .1 * math.sin(math.pi * min(1, (k - GULP) / .5))  # a swallow, then quiet, then a rumble
            shake = max(0, (k - RUMBLE) / (BURST - RUMBLE))
            jolt = int(round(math.sin(k * 40) * 2.5 * shake))
            return (self.cx + jolt, self.cy, 1 + round(gulp, 2)), None, {"boost": 1 + .5 * shake}
        if k < LAND:
            f = (k - BURST) / (LAND - BURST)
            cx, cy = self.way_out(ease(f) * .35 + f * .65, a, side)
            spin = int(f * 16) if f < .75 else 0
            return home, (cx, cy, 0 if f < .06 else 1 if f < .2 else big, "cheer" if spin == 0 else "float", side < 0), \
                {"rot": spin, "shades": 1, "trail": f, "boost": 1.5 - .5 * min(1, f * 3)}
        return home, (x, y + abs(math.sin((k - LAND) * 4)) * -3 * (k < LAND + 1.6), big, "cheer" if k < LAND + 1.6 else "float", side < 0), \
            {"shades": 1, "trail": 1 + (k - LAND) / (LAND - BURST), "shine": k - LAND}

    def rainbow(self, cv, f, a, side):
        """The cat's trail along the way out; the tail end catches up after it has landed."""
        seen = {}
        lo, hi = max(.03, f - .42), min(1.0, f)
        n = int((self.w + self.H) * 1.6)
        for i in range(int(lo * n), int(hi * n)):
            g = i / n
            x, y = self.way_out(ease(g) * .35 + g * .65, a, side)
            x2, y2 = self.way_out(ease(g + .01) * .35 + (g + .01) * .65, a, side)
            d = math.hypot(x2 - x, y2 - y) or 1
            nx, ny = (y2 - y) / d, -(x2 - x) / d  # across the path
            if ny > 0:
                nx, ny = -nx, -ny
            fade = .55 if g - lo < .1 else 0
            wob = math.sin(g * 60) * .8
            for b in range(-6, 6):
                o = b * .5 + wob
                seen[(int(round(x - nx * o)), int(round(y - ny * o)))] = (RAINBOW[(b + 6) // 2], fade)
        for (x, y), (c, fade) in seen.items():
            cv.put(x, y, mix(c, self.t["bg"], fade) if fade else rgb(c))

    def burst(self, cv, k):
        """Light shoots out of both poles and a ring runs outwards."""
        f = k - BURST + .15
        if not 0 <= f < 1.3:
            return
        for d in range(int(self.R * .9), int(self.R + f * 130)):
            if f > .6 and (d * 7) % 10 < (f - .6) * 16:  # breaks up as it fades
                continue
            for s in (-1, 1):
                for i in (-1, 0, 1) if d < self.R * 2.2 and f < .8 else (0,):
                    cv.put(int(round(self.cx - s * d * .13)) + i, int(self.cy + s * d), rgb("#ffffff" if i == 0 and d % 7 else self.t["pink"]))
        ring = self.R + f * 75
        if f < .9:
            for i in range(int(ring * 5)):
                an = i / (ring * 5) * 2 * math.pi
                x, y = int(self.cx + ring * math.cos(an)), int(self.cy + ring * .5 * math.sin(an))
                cv.put(x, y, mix(self.t["violet"], cv.get(x, y), f / .9))

    def shine(self, cv, k, x, y):
        """Stars twinkling round a cat that knows how good that was."""
        if k > 2.2:
            return
        for i, (dx, dy) in enumerate(((-11, -7), (11, -9), (-12, 4), (12, 3), (0, -14))):
            p = (k * 1.6 + i * .37) % 1
            for j in range(3 if p < .35 else 2 if p < .6 else 0):
                for ox, oy in ((j, 0), (-j, 0), (0, j), (0, -j)):
                    cv.put(int(x) + dx + ox, int(y) + dy + oy, rgb("#ffffff" if j == 0 else self.t["amber"]))

    def draw_cat(self, cv, now, where, k, x):
        """where = (x, y, size, pose, faces right); k = seconds into a kick or None; x = extras:
        rot quarter turns, sx / sy stretch, shades, wide eyes, bang, still (no kicking legs)"""
        t, extra = self.t, x
        x, y, size, pose, right = where
        dim = 0 if self.small and size else (.3, .12, 0)[size]
        col = {"W": "#eef3fa", "G": "#9fb0c8", "D": "#16233d", "K": "#e8964a", "S": "#b5642a", "L": "#ffe6c4", "P": "#ff9db0",
               "E": "#a9f5d0", "B": "#10131c", "O": t["orange"], "C": "#6b7c97", "R": t["amber"], "Y": t["pink"]}
        pal = {c: mix(v, t["bg"], dim) for c, v in col.items()}
        arms = pose in ("cheer", "panic")
        if size == 2:
            if pose in ("kick", "tuck"):
                body = KICK if pose == "kick" else TUCK
            else:
                pace = 0 if "still" in extra else 9 if pose == "panic" else 4 if pose == "cheer" else .8
                body = (CHEER if arms else BAT if pose == "bat" else FLOAT) + LEGS[(0, 1, 0, 2)[int(now * pace) % 4]]
            rows, width = HELMET + body, 13
        elif size == 1:
            rows, width = MID_KICK if pose in ("kick", "bat") else MIDDLE, 9
        else:
            rows, width = FAR, 7
        px = {}
        if size:  # tail in its own sleeve, tip bare
            n, hip = (8, 14) if size == 2 else (5, 9)
            for s in range(n):
                up = math.sin(now * (9 if pose == "panic" else 1.4) - s * .5) * s * .3 + s * s * .09
                for e in (0, 1) if size == 2 else (0,):
                    px[((2 if size == 2 else 1) - s, hip + e - int(round(up)))] = "K" if s >= n - 2 else "G" if e else "W"
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c != ".":
                    px[(i, j)] = c
        if size == 2:
            if arms:
                wave = int(now * 9) % 2 if pose == "panic" else 0
                for i in (-2, -1, 13, 14):
                    for j in range(8 - wave * (1 if i < 0 else -1), 12):
                        px[(i, j)] = "O" if j < 9 - wave * (1 if i < 0 else -1) else "W"
                for i in (0, 1, 11, 12):
                    px[(i, 12)] = "W"
            if "shades" in extra:
                for i in range(3, 10):
                    px[(i, 5)] = "B"
                    if i not in (5, 6, 7):
                        px[(i, 6)] = "B"
                glint = int(now * 6) % 12
                for i in (3, 8):
                    px[(i + (glint == 1), 5)] = "W" if glint < 2 else "Y"
            elif "wide" in extra:  # all pupils
                for i in (3, 4, 8, 9):
                    px[(i, 5)] = px[(i, 6)] = "B"
                px[(3, 5)] = px[(8, 5)] = "W"
            elif pose == "cheer" or (now % 5.7 < .3 and pose == "float"):  # happy or blinking: eyes shut
                for i in (3, 4, 8, 9):
                    px[(i, 5)], px[(i, 6)] = "K", "B"
            px[(2, 4)] = "G"  # a glint on the glass
        elif size == 1 and "shades" in extra:
            for i in range(2, 7):
                px[(i, 4)] = "B"
        if k is not None and .5 <= k < HIT:  # jetpack
            for i in range(1, 6):
                px[(-i - 1, len(rows) // 2 + 1 + (i * 3 + int(now * 12)) % 3)] = "R" if i < 3 else "O"
        # onto the screen: mirrored, turned by quarters, stretched
        mx, my, rot = width // 2, len(rows) // 2, extra.get("rot", 0) % 4
        sx, sy = extra.get("sx", 1), extra.get("sy", 1)
        x0, y0 = int(round(x)), int(round(y))
        for (i, j), c in px.items():
            i, j = i - mx, j - my
            if not right:
                i = -i
            for _ in range(rot):
                i, j = -j, i
            if sx == 1 == sy:
                cv.put(x0 + i, y0 + j, pal[c])
            else:
                for xx in range(math.floor(i * sx), max(math.floor(i * sx) + 1, math.floor((i + 1) * sx))):
                    cv.put(x0 + xx, y0 + math.floor(j * sy), pal[c])
        if extra.get("bang") or (k is not None and BACK - .2 < k < BACK + 1.1):  # "!"
            for j, row in enumerate(BANG):
                for i, c in enumerate(row):
                    if c != ".":
                        cv.put(x0 + i, y0 - my - 7 + j, pal[c])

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
        name, k = self.moment(now)[1:3]
        if name is None:
            return .25
        if name == "play":
            return .09
        if name == "fall":
            return .15 if GULP + .5 < k < RUMBLE else .2 if k > LAND + 2.2 else .08
        return .08 if k < GONE + .3 or k > BACK - .2 else .14

    def draw(self, cv, now, show_cat=True):
        t = self.t
        cv.txt.clear()
        for y in range(self.H):
            cv.px[y][:] = self.back[y]
        for x, y, tint, ph, sp in self.stars:
            b = math.sin(now * sp + ph)
            cv.put(x, y, mix(self.back[y][x], tint, .2 if b < -.3 else .5 if b < .5 else .9))
        self.comet(cv, now)
        a, name, k, side, n = self.moment(now)
        kick, extra = k if name == "kick" else None, {}
        if name in ("play", "fall"):
            hole, cat, extra = getattr(self, name)(now, a, k, side)
        else:
            hole, cat = self.hole_at(kick, side, n), self.cat_at(now, a, kick, side)
            extra = {"behind": name is None and math.sin(a) < 0}
        cat = cat if show_cat else None
        if cat and extra.get("behind"):
            self.draw_cat(cv, now, cat, kick, extra)
        if name == "fall":
            self.burst(cv, k)
        if hole:
            self.draw_hole(cv, now, *hole, boost=extra.get("boost", 1))
        if kick is not None:
            self.impact(cv, kick, side, n)
        if "trail" in extra:
            self.rainbow(cv, extra["trail"], a, side)
        if "shine" in extra and cat:
            self.shine(cv, extra["shine"], *cat[:2])
        if cat and not extra.get("behind"):
            self.draw_cat(cv, now, cat, kick, extra)

    def step(self, now=0.0):
        pass
