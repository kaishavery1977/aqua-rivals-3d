"""Startup intro: animated wordmark, real loading progress, dive into the menu.

The intro exists for two reasons.  It is the brand moment the game never had,
and - more practically - it gives the boot work somewhere to live: the five
menu screens and their textures used to be built in one blocking call before
the first frame, which left the window blank for over a second.  Now
``Game._boot_step()`` runs one job per frame while this module animates, and
the water level in the loading tank is that real progress.

Nothing here is a video file.  Every element is a DirectFrame or an
OnscreenText moved with ``setPos``/``setScale``/``setColor``, so the whole
sequence costs under a millisecond of CPU per frame and scales to any window
size.  It is skipped by any key or click, and skipped entirely when the game
is started by a verification tool.
"""

import math
import os

from direct.gui import DirectGuiGlobals as DGG

from direct.gui.DirectGui import DirectFrame
from direct.showbase import ShowBaseGlobal
from panda3d.core import Filename, Texture

import settings
import ui
import ui_art
from ui import C, icon, panel, px, text


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def _ease_out(t):
    t = _clamp(t)
    return 1.0 - (1.0 - t) ** 3


def _ease_in(t):
    t = _clamp(t)
    return t * t


def _ease_in_out(t):
    t = _clamp(t)
    return t * t * (3.0 - 2.0 * t)


def _ease_in_out_cubic(t):
    """Professional cubic ease-in-out for smooth UI transitions."""
    t = _clamp(t)
    return t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _ease_out_back(t):
    """Overshoot easing: rise past the target by ~10% and settle back.

    The slight overshoot is what makes a UI element read as a real object
    landing instead of a tween stopping; every AAA studio intro uses it.
    """
    t = _clamp(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    u = t - 1.0
    return 1.0 + c3 * u * u * u + c1 * u * u


def _texture(rel):
    """Load one texture from assets/ (the UI art cache is for generated art)."""
    path = os.path.join(settings.ASSETS, rel)
    tex = Texture(os.path.basename(path))
    if not tex.read(Filename.fromOsSpecific(path)):
        return None
    tex.setMagfilter(Texture.FTLinear)
    tex.setMinfilter(Texture.FTLinear)
    return tex


class Intro:
    """Black -> logo -> loading -> water wipe into the home screen."""

    # Wordmark geometry, in design pixels.  OnscreenText anchors text on its
    # baseline, so these are baselines, not centres.
    WORD_SIZE = 100
    WORD_Y = 66
    SUB_SIZE = 62
    SUB_Y = -24
    TAG_Y = -76
    TRACKING = 6

    # Loading tank.
    TANK_W = 560
    TANK_H = 52
    TANK_Y = -126
    FILL_H = 44

    # Brand glyph between the two wordmark lines (a fish sprite anchors the
    # identity the way a monogram would).
    GLYPH_W = 38
    GLYPH_H = 22
    GLYPH_Y = 34

    # Foam ripples riding the leading edge of the wipe.
    RIPPLE_H = 14

    # The dark offset copy behind a letter only reads as an outline while the
    # glyph is big enough; below this size it degenerates into a drop shadow
    # blur, so the outline node is simply not created.
    OUTLINE_MIN_SIZE = 48

    # Low-alpha sheen slid across the filled water every SWEEP_PERIOD s so
    # the bar reads as flowing water even at 100%.
    SWEEP_PERIOD = 1.5

    # Bubbles in each fish's wake (the swim-in only, hidden afterwards).
    TRAIL = 6

    def __init__(self, game):
        self.game = game
        self.root = ui.blend(ShowBaseGlobal.aspect2d.attachNewNode("intro"))
        # 60 sits above every menu screen and below ui.Fader (100).
        self.root.setBin("fixed", 60)
        self.root.hide()

        st = game.save["settings"]
        # The short repeat-launch version keeps every phase tighter.  From
        # the third launch on, an express path (logo flash -> wipe) respects
        # the player's time: launch_count increments every time the intro
        # runs all the way into the menu.
        self.short = bool(st.get("intro_seen"))
        self.express = self.short and int(st.get("launch_count", 0)) >= 2
        # Reduced motion: no letter overshoot, no bobbing, no pulse, a
        # static bar and plain fades.  It exists so the intro never becomes
        # a problem for photosensitive players.
        self.reduced = bool(st.get("reduced_motion", False))
        self.done = False
        self.phase = "black"
        self.t = 0.0
        self.phase_t = 0.0
        self._bar = 0.0
        self._built = False
        self._finished = False
        self._skipped = False

        self._letters = []
        self._fish = []
        self._word_half = 0.0
        self._bubbles = []
        self._hero_bubbles = []
        self._tank_bubbles = []
        self._glyph = None
        self._sweep = None
        self._ripples = []
        self._splash = None
        self._splash_done = False
        self._hint = None
        self._wash = None
        self._content = []

    # ------------------------------------------------------------------ build
    def prepare(self):
        """Create every node once.  Called before the first frame."""
        if self._built:
            return
        self._built = True
        self.root.show()
        self._build_backdrop()
        self._build_glow()
        self._build_bubbles()
        self._build_wordmark()
        self._build_tank()
        self._build_hero_bubbles()
        self._build_wash()
        self._apply_phase()

    def _build_backdrop(self):
        self.back = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(0.0, 0.0, 0.0, 1.0),
            frameSize=(px(-720), px(720), px(-420), px(420)))
        self._content.append(self.back)
        # Tiny brand splash: the first rendered frame ships a black screen
        # with this faint wordmark instead of an untextured window, which is
        # what the 0.4-0.7 s pre-intro gap used to look like.  game.py calls
        # one renderFrame() straight after, so the window is never blank.
        self._splash = text(self.root, "AQUA RIVALS 3D", 0, 4, 26, C["muted"],
                            font="title", shadow=False)
        self._splash.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self._splash)

    def _build_glow(self):
        tex = ui_art.radial_glow(256, (0.42, 0.86, 1.0), 0.75, 2.0)
        self.glow = icon(self.root, tex, 0, self.WORD_Y + 66, 780, 540,
                         (1, 1, 1, 0))
        self._content.append(self.glow)

    def _build_bubbles(self):
        tex = _texture("textures/bubble.png")
        if tex is None:
            return
        # Deterministic positions: a screenshot taken at a fixed time must
        # always show the same frame.
        for i in range(18):
            size = 9 + (i * 5) % 17
            x = -330 + (i * 137) % 660
            y0 = -390 + (i * 91) % 300
            speed = 42 + (i * 17) % 46
            node = icon(self.root, tex, x, y0, size, size, (0.72, 0.93, 1.0, 0))
            self._bubbles.append({"node": node, "x": x, "y": y0,
                                  "speed": speed, "size": size,
                                  "phase": (i * 0.37) % 1.0})
            self._content.append(node)

    def _text_width(self, node, size):
        """Width of a rendered word in design pixels, with a safe fallback."""
        try:
            return float(node.textNode.getWidth()) * size
        except Exception:
            return size * 0.62

    def _build_wordmark(self):
        """One OnscreenText per letter, kerned from the real font widths.

        Each entry in ``self._letters`` is a dict of the fill node plus its
        fixed centred x, because every animation step only moves the node
        between the letter's own x and the shared baseline.  Keeping the x
        here means no frame ever has to re-measure the font.

        Every letter can also carry a dark offset copy behind it.  A 2 px
        shift reads as an outline only while the glyph is large; below
        ``OUTLINE_MIN_SIZE`` it would stand as a drop shadow on a tiny
        glyph, so the copy is skipped entirely at small sizes.
        """
        unit = px(1.0) or 1.0
        letters = []
        widths = []
        outline_ok = self.WORD_SIZE >= self.OUTLINE_MIN_SIZE
        # The outline offset scales with the wordmark so the stroke keeps
        # its weight instead of shrinking into a smudge below ~2 px.
        outline_off = max(1.0, round(self.WORD_SIZE * 0.02))
        for ch in "AQUA":
            outline_node = None
            if outline_ok:
                outline_node = text(self.root, ch, 0, self.WORD_Y,
                                    self.WORD_SIZE, C["text"], font="title",
                                    shadow=False)
                if outline_node is not None:
                    outline_node.setFg((0.0, 0.0, 0.0, 0.0))
            node = text(self.root, ch, 0, self.WORD_Y, self.WORD_SIZE,
                        C["text"], font="title", shadow=False)
            if node is None:
                continue
            node.setFg((1, 1, 1, 0))
            # getWidth() is in font units; the node's own scale turns that
            # into world units, and only then can it become design pixels.
            try:
                w = float(node.textNode.getWidth()) * abs(node.getScale().x) / unit
            except Exception:
                w = self.WORD_SIZE * 0.62
            letters.append({"node": node, "outline": outline_node,
                            "off": outline_off if outline_node else 0})
            widths.append(max(w, 1.0))
        if not letters:
            return

        total = sum(widths) + self.TRACKING * (len(widths) - 1)
        self._word_half = total * 0.5
        x = -total * 0.5
        for letter, w in zip(letters, widths):
            cx = x + w * 0.5
            x += w + self.TRACKING
            node = letter["node"]
            node.setPos(px(cx), px(self.WORD_Y))
            node.setScale(px(self.WORD_SIZE) * 0.001)
            if letter["outline"] is not None:
                letter["outline"].setPos(px(cx + letter["off"]),
                                         px(self.WORD_Y - letter["off"]))
                letter["outline"].setScale(px(self.WORD_SIZE) * 0.001)
            letter["x"] = cx
            self._letters.append(letter)
            self._content.append(node)
            if letter["outline"] is not None:
                self._content.append(letter["outline"])

        self._build_glyph()
        self._build_fish()

        self.subtitle = text(self.root, "RIVALS 3D", 0, self.SUB_Y - 26,
                             self.SUB_SIZE, C["accent"], font="title",
                             shadow=False)
        self.subtitle.setFg((0.35, 0.90, 1.0, 0.0))
        self._content.append(self.subtitle)

        self.tagline = text(self.root, "ONE TANK.  TEN LEVELS.  NO MERCY.",
                            0, self.TAG_Y, 15, C["muted"], shadow=False)
        self.tagline.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self.tagline)

    def _build_glyph(self):
        """The small stylised fish between the two wordmark lines.

        A wordmark alone is pure text; this one sprite between AQUA and
        the RIVALS 3D baseline is the piece a viewer remembers, and it is
        literally built from the brand's own blue fish.
        """
        tex = _texture("brand/fish_blue.png")
        if tex is None:
            self._glyph = None
            return
        node = icon(self.root, tex, 0, self.GLYPH_Y, self.GLYPH_W,
                    self.GLYPH_H, (1, 1, 1, 0))
        node.hide()                 # stays parked until the lockup lifts it
        self._glyph = node
        self._content.append(node)

    def _update_glyph(self, alpha=1.0, lift=0.0):
        """Bob-and-settle for the glyph; 0 alpha parks it invisibly."""
        if self._glyph is None:
            return
        if alpha <= 0.0:
            self._glyph.setColor(1, 1, 1, 0.0)
            return
        self._glyph.show()
        reduced = self.reduced
        bob = 0.0 if reduced else 1.5 * math.sin(self.t * 2.4)
        drift = 0.0 if reduced else 1.4 * math.sin(self.t * 1.1)
        self._glyph.setPos(px(drift), 0, px(self.GLYPH_Y + bob + lift))
        self._glyph.setHpr(0, 0, 0.0 if reduced else
                           2.5 * math.sin(self.t * 1.9))
        self._glyph.setColor(1, 1, 1, _clamp(alpha))

    def _build_fish(self):
        """The two rivals from the brand lockup, one each side of AQUA.

        They are sprites rather than text so they keep the low-poly look of
        the tanks; the intro swims them in before the letters land, which is
        the reveal order the logo was designed around.
        """
        self._fish = []
        f_h = 0.66 * self.WORD_SIZE
        f_w = 1.62 * f_h
        gap = 0.42 * f_w
        y = self.WORD_Y + 0.34 * self.WORD_SIZE
        bubble = _texture("textures/bubble.png")
        for name, side in (("brand/fish_blue.png", -1), ("brand/fish_red.png", 1)):
            tex = _texture(name)
            if tex is None:
                continue
            home_x = side * (self._word_half + gap + f_w * 0.5)
            node = icon(self.root, tex, side * 760.0, y, f_w, f_h, (1, 1, 1, 0))
            # The wake: a short string of bubbles left behind the tail while
            # the fish travels.  Fixed count, allocated once, hidden after the
            # swim so the parked lockup costs nothing.
            trail = []
            if bubble is not None:
                for i in range(self.TRAIL):
                    size = 5.4 + (i % 3) * 1.9
                    drop = icon(self.root, bubble, side * 760.0, y, size, size,
                                (0.80, 0.96, 1.0, 0.0))
                    trail.append(drop)
                    self._content.append(drop)
            self._fish.append({"node": node, "home": home_x, "side": side,
                               "y": y, "phase": 0.0 if side < 0 else 0.55,
                               # The wake leaves from the tail, not the body.
                               "tail": side * 0.42 * f_w,
                               "trail": trail, "history": [], "wake": False})
            self._content.append(node)

    def _update_fish(self, elapsed, alpha=1.0, lift=0.0):
        """Swim the rivals in from their own sides, then let them hover.

        While a fish is travelling it throws a wider, faster tail beat and
        rolls slightly with the stroke, and it trails bubbles that fade with
        distance.  Once it reaches its mark both stop, so the finished lockup
        is rock steady.
        """
        if not self._fish:
            return
        # The express path headings the swim in so fast it lands before the
        # lockup flash; the reveal order stays rivals -> letters -> mark.
        swim_span = 0.30 if self.express else 0.85
        swim = _ease_out(_clamp(elapsed / swim_span))
        travelling = swim < 0.999
        for f in self._fish:
            side = f["side"]
            start = side * 760.0
            # Stroke amplitude decays as the fish arrives.
            stroke = 1.0 - swim
            if self.reduced:
                # Reduced motion: glide straight to the mark, no wobble.
                bob = glide = 0.0
                roll = 0.0
            else:
                bob = (2.4 + 3.6 * stroke) * math.sin(
                    self.t * (2.7 - 1.0 * swim) + f["phase"] * 6.283)
                glide = 1.6 * math.sin(self.t * 0.9 + f["phase"] * 2.4)
                # In-plane roll reads as the body yawing with the tail beat.
                roll = side * 7.5 * stroke * math.sin(
                    self.t * 9.5 + f["phase"] * 6.283)
            x = start + (f["home"] - start) * swim + glide
            f["node"].setPos(px(x), 0, px(f["y"] + bob + lift))
            f["node"].setHpr(0, 0, roll)
            f["node"].setColor(1, 1, 1, _clamp(swim * 1.7) * alpha)
            self._move_wake(f, x + f["tail"], f["y"] + bob, swim, travelling,
                            alpha, lift)

    def _move_wake(self, f, x, y, swim, travelling, alpha, lift):
        """Bubbles shed by the tail, spaced along the fish's recent path."""
        trail = f["trail"]
        if not trail:
            return
        if not travelling and not f["wake"]:
            return                      # parked: nothing to record or draw
        hist = f["history"]
        hist.insert(0, (x, y))
        del hist[3 * self.TRAIL:]
        if not travelling:
            for node in trail:
                node.setColor(0.80, 0.96, 1.0, 0.0)
            f["wake"] = False
            return
        f["wake"] = True
        for i, node in enumerate(trail):
            idx = (i + 1) * 3
            if idx >= len(hist):
                node.setColor(0.80, 0.96, 1.0, 0.0)
                continue
            hx, hy = hist[idx]
            fade = 0.80 * (1.0 - i / float(len(trail))) ** 1.3
            node.setPos(px(hx), 0, px(hy + lift - i * 1.1))
            node.setColor(0.80, 0.96, 1.0, fade * alpha * _clamp(swim * 2.4))

    def _build_hero_bubbles(self):
        """A small set of larger, pulsing bubbles clustered around the
        wordmark so the logo phase has a clear focal point.
        """
        tex = _texture("textures/bubble.png")
        if tex is None:
            return
        for i in range(2):
            size = 16 + i * 3
            x = -180 + i * 200
            y0 = self.WORD_Y - 30
            speed = 26 + i * 6
            node = icon(self.root, tex, x, y0, size, size, (0.72, 0.93, 1.0, 0))
            self._hero_bubbles.append({"node": node, "x": x, "y": y0,
                                        "speed": speed, "size": size,
                                        "phase": i * 0.7})
            self._content.append(node)

    def _build_tank(self):
        """The loading channel, filled left to right like a rising flow.

        The water is one frame anchored at its left edge, so one setScale()
        per frame grows it sideways without rebuilding geometry.  A soft
        glow rides the leading edge with a crisp meniscus line on it, so the
        front of the water visibly travels as progress climbs.  Bubbles are
        spread across the whole channel but only surface once the front has
        passed them, which reads as water pouring in.
        """
        self.tank_root = self.root.attachNewNode("intro_tank")
        self.tank_root.hide()
        self.tank_panel = panel(self.tank_root, 0, self.TANK_Y, self.TANK_W,
                                self.TANK_H, 18, style="sunken", alpha=0.72)
        left = -self.TANK_W * 0.5 + 7
        channel = self.TANK_W - 14
        self._fill_left = left
        self._fill_w = channel
        self.water = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.10, 0.62, 0.80, 0.92),
            frameSize=(px(0), px(channel),
                       px(-self.FILL_H * 0.5), px(self.FILL_H * 0.5)),
            pos=(px(left), 0, px(self.TANK_Y)))
        self.water.setScale(0.001, 1, 1)
        self.water.hide()

        # A whisper-thin specular line along the top of the channel.
        self.sheen = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.80, 0.97, 1.0, 0.14),
            frameSize=(px(-channel * 0.5), px(channel * 0.5), px(-2), px(2)),
            pos=(0, 0, px(self.TANK_Y + self.FILL_H * 0.5 - 5)))

        # The leading edge: a soft glow plus a crisp line the same height
        # as the water.  Both ride the front as it moves.
        glow_tex = ui_art.radial_glow(128, (0.70, 0.96, 1.0), 0.85, 1.6)
        self._lead = icon(self.tank_root, glow_tex, left, self.TANK_Y,
                          34, self.TANK_H - 8, (1, 1, 1, 0))
        self._lead_line = DirectFrame(
            parent=self.tank_root, relief=DGG.FLAT,
            frameColor=(0.62, 0.95, 1.0, 0.0),
            frameSize=(px(-1.6), px(1.6),
                       px(-self.FILL_H * 0.5 + 4), px(self.FILL_H * 0.5 - 4)),
            pos=(px(left), 0, px(self.TANK_Y)))

        # A soft sheen that is slid sideways across the filled water so the
        # channel reads as moving liquid even once the bar sits at 100%.
        sweep_tex = ui_art.radial_glow(128, (0.85, 0.98, 1.0), 0.45, 2.4)
        self._sweep = icon(self.tank_root, sweep_tex, left, self.TANK_Y,
                           110, self.FILL_H - 8, (1, 1, 1, 0))

        bubble = _texture("textures/bubble.png")
        if bubble is not None:
            for i in range(7):
                size = 4 + (i * 3) % 7
                x = -210 + (i * 67) % 420
                node = icon(self.tank_root, bubble, x, self.TANK_Y, size, size,
                            (0.80, 0.96, 1.0, 0.0))
                self._tank_bubbles.append({
                    "node": node, "x": x, "y": self.TANK_Y,
                    "speed": 18 + i * 5, "size": size,
                    "phase": (i * 0.43) % 1.0})

        self.status = text(self.root, "FILLING THE TANK", 0,
                           self.TANK_Y - 52, 15, C["muted"], shadow=False)
        self.status.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self.status)

        self.percent = text(self.root, "", 0, self.TANK_Y - 78, 13,
                            C["accent"], shadow=False)
        self.percent.setFg((0.35, 0.90, 1.0, 0.0))
        self._content.append(self.percent)

        self._hint = text(self.root, "PRESS ANY KEY TO SKIP", 0, -320, 13,
                          C["muted"], shadow=False)
        self._hint.setFg((0.60, 0.75, 0.84, 0.0))
        self._content.append(self._hint)

    def _build_wash(self):
        # A tall frame whose top edge fades out: the leading edge of the
        # water.  Sliding it up wipes the screen; sliding it further up
        # reveals whatever is behind it.
        # The texture is only 8 px wide and is stretched over the full 1440
        # design-px width, so we use the shimmer variant to turn that stretch
        # into a faint moving-water front instead of a flat curtain.
        self._wash_shimmer = 0.05 + 0.03 * math.sin(self.t * 1.8)
        tex = ui_art.gradient_overlay_shimmer(
            8, 256, top=(0.02, 0.13, 0.20), bottom=(0.008, 0.06, 0.10),
            top_alpha=0.0, bottom_alpha=1.0, shimmer=self._wash_shimmer)
        self._wash = DirectFrame(
            parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 1),
            frameTexture=tex,
            frameSize=(px(-720), px(720), px(-700), px(700)))
        self._wash.setPos(0, 0, px(-1000))
        self._wash.hide()

        # Two thin foam lines ride just above the wash's leading edge, and
        # their shimmer texture plus a slow roll wobble turns a flat
        # curtain top into a "water receding" front.
        foam = ui_art.gradient_overlay_shimmer(
            8, 96, top=(0.86, 0.97, 1.0), bottom=(0.72, 0.94, 1.0),
            top_alpha=0.0, bottom_alpha=0.55, shimmer=0.12)
        self._ripples = []
        for i in range(2):
            ripple = DirectFrame(
                parent=self.root, relief=DGG.FLAT, frameColor=(1, 1, 1, 1),
                frameTexture=foam,
                frameSize=(px(-720), px(720),
                           px(-self.RIPPLE_H * 0.5), px(self.RIPPLE_H * 0.5)))
            ripple.hide()
            self._ripples.append({"node": ripple, "lift": 4 + i * 11,
                                  "base": 0.85 if i == 0 else 0.45,
                                  "phase": i * 2.1})

    # ------------------------------------------------------------------ timing
    def _durations(self):
        """Phase lengths in seconds.

        The full version is a ~7 s trailer so a first-time player actually
        sees the wordmark land; the repeat-launch variant keeps the same
        grammar at a third of the length.  From the third launch on the
        express path keeps only the brand beat: logo flash -> wipe, every
        phase at a sprint.  Everything stays skippable from ``skip_after``.
        """
        if self.express:
            return {"black": 0.15, "logo": 0.60, "lockup": 0.15,
                    "min_loading": 0.40, "cover": 0.25, "reveal": 0.35,
                    "skip_after": 0.25}
        if self.short:
            return {"black": 0.30, "logo": 1.20, "lockup": 0.45,
                    "min_loading": 0.90, "cover": 0.35, "reveal": 0.55,
                    "skip_after": 0.45}
        return {"black": 0.60, "logo": 2.30, "lockup": 0.90,
                "min_loading": 1.90, "cover": 0.55, "reveal": 0.80,
                "skip_after": 0.85}

    def _to(self, phase):
        """Enter a phase and fire its one-shot audio beat."""
        self.phase = phase
        self.phase_t = 0.0
        # Each stage lands its own sound instead of firing the whole
        # soundstage at once: the wordmark click lands with the lockup, the
        # pump spins up with the loading channel, and the wash takes the
        # whoosh and the fish splash.
        if phase == "black":
            self._beat("intro_bubble", express_ok=True)
        elif phase == "logo":
            self._beat("intro_letter")
        elif phase == "lockup":
            self._beat("intro_lockup", express_ok=True)
        elif phase == "loading":
            self._beat("pump_whirr")
        elif phase == "cover":
            self._beat("whoosh", express_ok=True)
            self._beat("fish_splash")
        self._apply_phase()

    def _sting(self, name, express_ok=False):
        """Play one intro sound when SFX is audible (a mute must not spin
        up a pump for nobody).  Express launches keep only the wash."""
        if self.express and not express_ok:
            return
        audio = getattr(self.game, "audio", None)
        if audio is None or audio.sfx_volume <= 0.0:
            return
        try:
            sound = audio.get(name)
        except Exception:
            return
        if sound is None:
            return
        try:
            sound.setVolume(audio.sfx_volume)
            sound.play()
        except Exception:
            pass

    def _beat(self, name, express_ok=False):
        """Play one intro sound when SFX is audible."""
        if self.express and not express_ok:
            return
        audio = getattr(self.game, "audio", None)
        if audio is None or audio.sfx_volume <= 0.0:
            return
        try:
            sound = audio.get(name)
        except Exception:
            return
        if sound is None:
            return
        try:
            sound.setVolume(audio.sfx_volume)
            sound.play()
        except Exception:
            pass

    def _beat(self, name, express_ok=False):
        """Play one intro sound when SFX is audible."""
        if self.express and not express_ok:
            return
        audio = getattr(self.game, "audio", None)
        if audio is None or audio.sfx_volume <= 0.0:
            return
        try:
            sound = audio.get(name)
        except Exception:
            return
        if sound is None:
            return
        try:
            sound.setVolume(audio.sfx_volume)
            sound.play()
        except Exception:
            pass

    def _apply_phase(self):
        """Show or hide the pieces that belong to the current phase."""
        if not self._built:
            return
        show_tank = self.phase in ("loading", "cover")
        if show_tank:
            self.tank_root.show()
        else:
            self.tank_root.hide()
        filled = show_tank and self._bar > 0.004
        self.water.setScale(max(0.001, self._bar), 1, 1)
        if filled:
            self.water.show()
        else:
            self.water.hide()
        # The leading edge only exists while the water front is still moving;
        # at 100% it dissolves so the filled channel reads as calm.
        lead = filled and self._bar < 0.9995
        if lead:
            x = self._fill_left + self._fill_w * self._bar
            bob = 0.0 if self.reduced else 2.2 * math.sin(self.t * 2.3)
            self._lead.setPos(px(x), 0, px(self.TANK_Y + bob))
            self._lead.setColor(1, 1, 1, 0.85)
            self._lead_line.setPos(px(x), 0, px(self.TANK_Y + bob))
            self._lead_line["frameColor"] = (0.62, 0.95, 1.0, 0.85)
            self._lead.show()
            self._lead_line.show()
        else:
            self._lead.hide()
            self._lead_line.hide()
        if self._sweep is not None:
            # The sheen belongs to the loading channel only, so a wipe that
            # covers the screen mid-fill takes it away too.
            if self.phase == "loading" and filled and not self.reduced:
                self._update_sweep()
            else:
                self._sweep.setColor(1, 1, 1, 0.0)

    def _update_sweep(self):
        """One low-alpha water glint travelling the channel left to right.

        The glint is only ever drawn where the fill has already arrived,
        which keeps the sheen inside the water instead of over the glass.
        """
        if self._sweep is None:
            return
        half = 55.0                        # half of the sweep texture width
        span = self._fill_w + 2.0 * half
        travel = ((self.t % self.SWEEP_PERIOD) / self.SWEEP_PERIOD) * span
        x = self._fill_left + travel - half
        front = self._fill_left + self._fill_w * self._bar
        # Fade in once the glint's leading edge is inside the water and out
        # at both ends of its run, so it never pops at the channel wall.
        lead_edge = x + half
        inside = _clamp((front - lead_edge) / 48.0)
        ends = _clamp(travel / 60.0) * _clamp((span - travel) / 60.0)
        self._sweep.setPos(px(x), 0, px(self.TANK_Y))
        self._sweep.setColor(1, 1, 1, 0.30 * inside * ends)

    # ------------------------------------------------------------------ update
    def update(self, dt):
        if self.done or not self._built:
            return
        self.t += dt
        self.phase_t += dt
        phase = self.phase
        if phase == "black":
            self._update_black(dt)
        elif phase == "logo":
            self._update_logo(dt)
        elif phase == "lockup":
            self._update_lockup(dt)
        elif phase == "loading":
            self._update_loading(dt)
        elif phase == "cover":
            self._update_cover(dt)
        elif phase == "reveal":
            self._update_reveal(dt)

    def _update_black(self, dt):
        self._move_bubbles(dt, alpha_scale=0.0)
        # The splash card quietly brands even the black frame: it was a
        # plain untextured window before this.
        if self._splash is not None and not self._splash_done:
            if self.reduced:
                splash_alpha = 0.45
            else:
                span = self._durations()["black"]
                splash_alpha = 0.45 * _ease_out(self.phase_t / max(span, 0.01))
            self._splash.setFg((0.60, 0.75, 0.84, splash_alpha))
        if self.phase_t >= self._durations()["black"]:
            # Its job is done: hand the frame to the wordmark phase.
            self._splash_done = True
            if self._splash is not None:
                self._splash.setFg((0.60, 0.75, 0.84, 0.0))
                self._splash.hide()
            self._start_sting()
            self._to("logo")

    def _start_sting(self):
        """One-shot brand sting under the wordmark (full intro only).

        The short repeat-launch version is too brief for the 6.3 s sting, so
        it starts straight into the loading screen in silence.
        """
        if self.short:
            return
        if self.game is None or getattr(self.game, "audio", None) is None:
            return
        if self.game.audio.sfx_volume <= 0.0:
            return                      # a muted player gets a silent tape
        try:
            sound = self.game.audio.get("intro_sting")
        except Exception:
            return
        if sound is None:
            return
        # Only real AudioSound calls here.  Earlier revisions used setX/setZ/
        # setRoomGain, which do not exist on an AudioSound, and the resulting
        # AttributeError skipped play() entirely - that is why the intro was
        # silent.  A guarded 3D placement is the most we can do cheaply.
        try:
            sound.setVolume(self.game.audio.sfx_volume)
        except Exception:
            pass
        try:
            sound.set3dAttributes(0.0, 1.0, 0.0, 0.0, 0.0, 0.0)
        except Exception:
            pass
        try:
            sound.play()
        except Exception:
            pass

        # A soft water aerator under the whole intro: the tank is filling.
        try:
            aerator = self.game.audio.get("water_aerator")
            if aerator is not None:
                aerator.setVolume(self.game.audio.sfx_volume * 0.8)
                aerator.play()
        except Exception:
            pass

    def _stop_sting(self):
        for name in ("intro_sting", "water_aerator", "pump_whirr"):
            try:
                self.game.audio.stop(name)
            except Exception:
                pass

    def _update_logo(self, dt):
        durations = self._durations()
        span = durations["logo"]
        k = _clamp(self.phase_t / span)
        # 3D camera motion: gentle orbit and zoom with easing curves
        orbit = 0.0 if self.reduced else math.sin(self.t * 0.15) * 0.5
        zoom = 0.98 + 0.02 * _ease_out(_clamp(self.phase_t / 0.80))  # subtle zoom

        # Professional glow bloom behind the wordmark with color shift and depth.
        glow_k = _ease_out(_clamp(self.phase_t / 0.80))
        # Subtle color shift from cool to warm for visual interest
        r_shift = 0.05 * _ease_in_out_cubic(glow_k)
        g_shift = -0.03 * _ease_in_out_cubic(glow_k)
        b_shift = 0.0 * _ease_in_out_cubic(glow_k)
        self.glow["frameColor"] = (1 + r_shift, 1 + g_shift, 1 + b_shift, 0.90 * glow_k)
        scale = (0.78 + 0.26 * glow_k) * zoom
        self.glow.setScale(scale, 1, scale)
        # Enhanced pulsing bloom syncopated with the phase for rhythmic interest
        if self.reduced:
            pulse = 0.92
        else:
            pulse = 0.85 + 0.15 * math.sin(self.t * 3.2 + self.phase_t * 0.5)
        self.glow.setColorScale(1 + r_shift, 1 + g_shift, 1 + b_shift, pulse)
        # Orbit the wordmark in a gentle circle (depth perception).
        # The intro root holds the wordmark, glow, bubbles and tank, so an
        # orbit here is free and never leaves the tank's frame.
        self.root.setPos(px(orbit), 0, px(-orbit * 0.6))

        # Letters rise, overshoot their landing and settle: one every 0.24 s,
        # each taking 0.58 s.  After landing they coast on a slow offset bob
        # so the word breathes until the wipe takes it away.
        # 3D depth: each letter has slight Z-variation based on position
        # for a extruded/embedded feel, plus intentional chromatic aberration
        # that reads as a directional light source from above.
        # Reveal order: the rivals swim in first, then the letters land one by
        # one to complete the mark.  The short repeat-launch version keeps the
        # same order at a tighter cadence so it still finishes inside the
        # phase, and the express path sprints through it.
        self._update_fish(self.phase_t)
        if self.express:
            lead, stagger, rise = 0.06, 0.06, 0.20
        else:
            lead = 0.16 if self.short else 0.40
            stagger = 0.14 if self.short else 0.24
            rise = 0.45 if self.short else 0.58
        for i, letter in enumerate(self._letters):
            node = letter["node"]
            local = _clamp((self.phase_t - lead - i * stagger) / rise)
            # Reduced motion swaps the overshoot for a plain ease-out: the
            # letters land exactly where they settle.
            eased = _ease_out(local) if self.reduced else _ease_out_back(local)
            if local < 1.0:
                # Slight per-letter depth offset so the word reads as
                # extruded rather than as four flat glyphs.
                depth = 0.0 if self.reduced else (i % 4 - 1.5) * 1.2
                node.setPos(px(letter["x"]),
                            px(self.WORD_Y - 66 * (1.0 - eased) + depth))
                # Chromatic aberration: a couple of percent at most, which is
                # all a 100 px glyph can take before it reads as a colour bug.
                if self.reduced:
                    r_off = g_off = b_off = 0.0
                else:
                    light_angle = self.t * 2.0 + i * 1.5
                    r_off = 0.02 * math.sin(light_angle) * local
                    g_off = 0.02 * math.sin(light_angle + 2.09) * local
                    b_off = 0.02 * math.sin(light_angle + 4.18) * local
                node.setFg((1.0 + r_off, 1.0 + g_off, 1.0 + b_off,
                            _clamp(local * 2.0)))
                node.setScale(px(self.WORD_SIZE) * max(0.001, eased))
                self._follow_outline(
                    letter, letter["x"],
                    self.WORD_Y - 66 * (1.0 - eased) + depth,
                    max(0.001, eased), alpha=0.88 * _clamp(local * 2.0))
            else:
                self._settle_letter(letter, i)
        # Move hero bubbles for focal point in logo phase.
        self._move_hero_bubbles(dt)
        # Shimmering water surface: animated alpha across the wipe.
        self._move_bubbles(dt, alpha_scale=_clamp(k * 1.6) * 0.75)
        # The drift is kept for the whole phase; the lockup hands the root
        # back at identity so the loading tank never sits off its panel.
        if self.phase_t >= span:
            self.root.setPos(0, 0, 0)
            self.root.setScale(1.0, 1.0, 1.0)
            self._to("lockup")

    def _follow_outline(self, letter, x, y, eased_scale=1.0, alpha=None):
        """Keep a letter's dark copy exactly 1 stroke behind its fill.

        The outline offset scales with the eased glyph size so the dark
        stroke hugs the edge while the letter lands instead of lagging a
        shadow behind a moving shape.
        """
        outline = letter.get("outline")
        if outline is None:
            return
        off = letter["off"] * eased_scale
        outline.setPos(px(x + off), px(y - off))
        outline.setScale(px(self.WORD_SIZE) * max(0.001, eased_scale))
        if alpha is not None:
            outline.setFg((0.0, 0.0, 0.0, alpha))

    def _settle_letter(self, letter, i, alpha=1.0, lift=0.0):
        """A landed letter: full opacity, gentle slow bob, correct scale.

        ``lift`` raises the wordmark as a block (the loading hand-off and the
        wipe both use it) and ``alpha`` fades it, so a phase change reads as a
        camera move instead of a cut.
        """
        node = letter["node"]
        if self.reduced:
            bob = orbit_depth = 0.0
            warm = 0.0
            breathe = 1.0
        else:
            bob = 2.5 * math.sin(self.t * 1.7 + i * 0.55)
            orbit_depth = 0.8 * math.cos(self.t * 2.0 + i * 0.7)
            # A slow, very small warm/cool shimmer keeps the glyphs alive.
            sparkle = 0.5 * math.sin(self.t * 5.0 + i * 1.3)
            warm = 0.06 * sparkle * math.sin(self.t * 3.0)
            breathe = 1.0 + sparkle * 0.01
        node.setPos(px(letter["x"]), px(self.WORD_Y + bob + orbit_depth + lift))
        node.setFg((1.0 + warm, 1.0, 1.0 - warm * 0.5, alpha))
        node.setScale(px(self.WORD_SIZE) * breathe)
        outline = letter.get("outline")
        if outline is not None:
            self._follow_outline(letter, letter["x"],
                                 self.WORD_Y + bob + orbit_depth + lift,
                                 breathe, alpha=0.88 * alpha)

    def _update_lockup(self, dt):
        durations = self._durations()
        span = durations["lockup"]
        # The motion lives in the first 0.65 s; the rest is a held pose so
        # the lockup gets a beat of its own before the loading tank takes
        # over the screen.  The repeat-launch lockup is only 0.45 s long, so
        # its ease has to finish inside that window instead, and express
        # runs its ease inside a 0.15 s flash.
        k_span = 0.10 if self.express else (0.30 if self.short else 0.65)
        k = _ease_out(_clamp(self.phase_t / k_span))

        self._update_fish(9.9)
        self.subtitle.setPos(0, px(self.SUB_Y - 26 + 26 * k))
        self.subtitle.setFg((0.35, 0.90, 1.0, k))
        # The tagline rises into place slightly later than the sub-title.
        if self.express:
            t_start, t_span = 0.03, 0.09
        elif self.short:
            t_start, t_span = 0.10, 0.28
        else:
            t_start, t_span = 0.28, 0.55
        tk = _clamp((self.phase_t - t_start) / t_span)
        self.tagline.setPos(0, px(self.TAG_Y + 8 * (1.0 - tk)))
        self.tagline.setFg((0.60, 0.75, 0.84, tk * 0.9))
        # The brand glyph surfaces with the subtitle: it is the last piece
        # of the lockup to arrive, so the eye reads word -> rivals fish ->
        # mark.
        self._update_glyph(alpha=0.55 + 0.45 * tk, lift=0.0)
        # Cross-fade the glow from its logo-phase palette into the lockup
        # palette so the shift reads as a continuous move, not a hard swap.
        # Cross-fade the glow from its logo-phase palette into the lockup
        # palette so the shift reads as a continuous move, not a hard swap.
        # _update_logo() computes r_shift/g_shift/b_shift/pulse locally, so
        # recompute the same values here instead of referencing them.
        logo_k = _ease_out(_clamp(min(1.0, (self.phase_t - 0.0) / 0.40)))
        r_shift = 0.05 * _ease_in_out_cubic(logo_k)
        g_shift = -0.03 * _ease_in_out_cubic(logo_k)
        b_shift = 0.0 * _ease_in_out_cubic(logo_k)
        pulse = 0.85 + 0.15 * math.sin(self.t * 3.2 + self.phase_t * 0.5)
        logo_color = (1 + r_shift, 1 + g_shift, 1 + b_shift, pulse)
        lockup_color = (1, 1, 1, 0.90 + 0.08 * math.sin(math.pi * k))
        merged = tuple(a * logo_k + b * (1.0 - logo_k)
                       for a, b in zip(logo_color, lockup_color))
        self.glow["frameColor"] = merged
        self.glow.setColorScale(*merged)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i)
        self._move_bubbles(dt, alpha_scale=0.75)
        if self.phase_t >= span:
            self._to("loading")

    def _update_loading(self, dt):
        durations = self._durations()
        target = 1.0
        try:
            target = float(self.game.boot_progress())
        except Exception:
            pass
        # Ease toward the real number so a burst of jobs reads as smooth
        # motion instead of a jump.  The bar never goes backwards: a skip
        # jumps it to 100% while work continues behind it.  The rate is fast
        # enough that it reaches 100% within a few frames of the last job.
        target = max(target, self._bar)
        self._bar += (target - self._bar) * min(1.0, dt * 9.0)
        if target - self._bar < 0.008:
            self._bar = target
        self._apply_phase()
        # The tank slides up and fades in when the loading phase starts.
        tank_k = _ease_out(self.phase_t / 0.32)
        self.tank_root.setColorScale(1, 1, 1, tank_k)
        self.tank_root.setZ(px(-16 * (1.0 - tank_k)))
        self._move_bubbles(dt, alpha_scale=0.35)
        self._move_tank_bubbles(dt)
        # The finished lockup stays on screen at full strength until the wipe
        # arrives: it lifts a little as the tank rises, but it must not dim,
        # or AQUA is left alone above the loading bar with the rest of the
        # mark apparently deleted.
        lift = 18.0 * _ease_out(_clamp(self.phase_t / 0.90))
        self._update_fish(9.9, lift=lift)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i, lift=lift)
        self._update_glyph(alpha=1.0, lift=lift)
        self.subtitle.setPos(0, px(self.SUB_Y + lift))
        self.subtitle.setFg((0.35, 0.90, 1.0, 1.0))
        self.tagline.setPos(0, px(self.TAG_Y + lift))
        self.tagline.setFg((0.60, 0.75, 0.84, 0.9))

        percent = int(round(self._bar * 100))
        label = self._loading_label()
        ui.set_text(self.status, label)
        ui.set_text(self.percent, "%d%%" % percent)
        fade = _clamp(self.phase_t * 3.0)
        self.status.setFg((0.60, 0.75, 0.84, fade))
        self.percent.setFg((0.35, 0.90, 1.0, fade))

        # The hint shows early (readers give up on long intros fast), at a
        # low base alpha, then starts to pulse once the wordmark has had
        # its moment.  Reduced motion keeps it at a steady, higher alpha
        # instead of flashing.
        if self.reduced:
            hint_alpha = _clamp((self.t - 1.0) / 0.35) * 0.42
        else:
            stim = _clamp((self.t - 2.1) / 0.5)
            hint_alpha = (_clamp((self.t - 1.0) / 0.5) * 0.14
                          + stim * (0.30 + 0.18 * math.sin(self.t * 3.4)))
        if self._hint is not None:
            self._hint.setFg((0.60, 0.75, 0.84, max(0.0, hint_alpha)))

        ready = self._bar >= 0.999 and (self._skipped or self.phase_t >= durations["min_loading"])
        if ready or self.phase_t > 8.0:
            self._to("cover")

    def _loading_label(self):
        """Name the boot stage the player is actually waiting through.

        The old labels were a charmless rhyme; these ones name the real
        work: which kind of job the boot queue is running right now.  The
        layer that is furthest along still being in the queue is the stage
        being waited on.
        """
        queue = getattr(self.game, "_boot_queue", [])
        if not queue:
            return "ALMOST READY"
        remaining = {label for label, _, _, _ in queue}
        if "texture" in remaining:
            return "DECODING TEXTURES"
        if "screen" in remaining:
            return "BUILDING SCREENS"
        if "showcase" in remaining:
            return "WARMING THE WATER"
        return "ALMOST READY"

    def _move_tank_bubbles(self, dt):
        """Bubbles inside the loading channel.

        Each bubble sits at a fixed x, so the front of the water has to pass
        it before it lights up - that is what makes the fill read as a flow
        arriving rather than a template scaling.
        """
        if not self._tank_bubbles:
            return
        front = self._fill_left + self._fill_w * self._bar
        for b in self._tank_bubbles:
            if self.reduced:
                x, y = b["x"], b["y"]
            else:
                x = b["x"] + math.sin(self.t * 1.9 + b["phase"] * 6.28) * 6
                y = b["y"] + math.sin(self.t * 2.8 + b["phase"] * 9.4) * 7
            b["node"].setPos(px(x), 0, px(y))
            inside = _clamp((front - b["x"]) / 40.0)
            b["node"].setColor(0.80, 0.96, 1.0, 0.38 * inside)

    def _update_cover(self, dt):
        # After a skip the wipe hurries: the player has already made their
        # choice and wants the menu.
        shrink = 0.55 if self._skipped else 1.0
        span = self._durations()["cover"] * shrink
        k = _ease_in_out(self.phase_t / span)
        # The whole lockup fades out under the rising water - letters, fish,
        # sub-title and tagline together - which is what makes the wipe feel
        # shot rather than switched.
        fade = max(0.0, 1.0 - k)
        lift = 18.0 + 30.0 * k
        self._update_fish(9.9, alpha=fade, lift=lift)
        for i, letter in enumerate(self._letters):
            self._settle_letter(letter, i, alpha=fade, lift=lift)
        self._update_glyph(alpha=fade, lift=lift)
        self.subtitle.setPos(0, px(self.SUB_Y + lift))
        self.subtitle.setFg((0.35, 0.90, 1.0, fade))
        self.tagline.setPos(0, px(self.TAG_Y + lift))
        self.tagline.setFg((0.60, 0.75, 0.84, 0.9 * fade))
        # Top edge travels from below the screen to above it, with two foam
        # lines riding the front.
        top = -420 + 860 * k
        self._wash.show()
        self._wash.setZ(px(top - 700))
        self._update_ripples(top, alpha=0.9 * _clamp(fade * 2.0 + 0.2))
        if k >= 1.0:
            self._swap()

    def _update_ripples(self, edge, alpha=1.0):
        """Draw the two foam lines at the water's leading edge, or hide
        them when ``alpha`` reaches 0 (the mark phase after the wipe)."""
        for r in self._ripples if hasattr(self, "_ripples") else ():
            node = r["node"]
            if alpha <= 0.0:
                node["frameColor"] = (1, 1, 1, 0.0)
                node.hide()
                continue
            node.show()
            bob = 0.0 if self.reduced else 2.6 * math.sin(self.t * 3.1 + r["phase"])
            roll = 0.0 if self.reduced else 1.1 * math.sin(self.t * 1.7 + r["phase"])
            node.setPos(0, 0, px(edge + r["lift"] + bob))
            node.setHpr(0, 0, roll)
            node["frameColor"] = (1, 1, 1, alpha * r["base"])

    def _swap(self):
        """Fully covered: finish boot work, then let the water recede."""
        for node in self._content:
            node.hide()
        if self._hint is not None:
            self._hint.hide()
        self.tank_root.hide()
        self._bar = 1.0
        self._to("reveal")          # also hides the tank fill
        if not self._finished:
            self._finished = True
            try:
                self.game._finish_boot()
                # One frame while the wash still covers everything: the menu
                # textures upload here instead of on the first visible frame
                # of the reveal, which used to hitch for ~60 ms.
                self.game.graphicsEngine.renderFrame()
            except Exception as e:
                print("  intro hand-off warning: %s" % e)

    def _update_reveal(self, dt):
        span = self._durations()["reveal"] * (0.62 if self._skipped else 1.0)
        k = _ease_in_out(self.phase_t / span)
        top = 440 + 1500 * k
        self._wash.setZ(px(top - 700))
        # The foam keeps riding the receding edge, then dissolves as the
        # water leaves the screen.
        self._update_ripples(top, alpha=0.9 * _clamp(1.6 - 1.4 * k))
        if k >= 1.0:
            self._wash.hide()
            self._update_ripples(0.0, alpha=0.0)
            self.root.hide()
            self.done = True
            try:
                self.game.intro_finished()
            except Exception as e:
                print("  intro finish warning: %s" % e)

    # ------------------------------------------------------------------ pieces
    def _move_bubbles(self, dt, alpha_scale=1.0):
        if not self._bubbles:
            return
        for b in self._bubbles:
            b["y"] += b["speed"] * dt
            if b["y"] > 330:
                b["y"] = -400
            # Reduced motion keeps the rise but stops the sideways sway and
            # the pulsing: the tank still feels alive yet never flickers.
            x = (b["x"] if self.reduced
                 else b["x"] + math.sin(self.t * 0.9 + b["phase"] * 6.28) * 9)
            b["node"].setPos(px(x), 0, px(b["y"]))
            fade = _clamp((b["y"] + 400) / 120.0) * _clamp((330 - b["y"]) / 90.0)
            pulse = 0.90 if self.reduced else 0.75
            b["node"].setColor(0.72, 0.93, 1.0, pulse * fade * alpha_scale)

    def _move_hero_bubbles(self, dt):
        """A couple of larger, faster bubbles near the wordmark that pulse so
        the logo phase has a clear focal point instead of only generic drift.
        """
        if not getattr(self, "_hero_bubbles", None):
            return
        for b in self._hero_bubbles:
            b["y"] += b["speed"] * dt
            if b["y"] > 80:
                b["y"] = -90
            x = (b["x"] if self.reduced
                 else b["x"] + math.sin(self.t * 0.7 + b["phase"] * 6.28) * 14)
            b["node"].setPos(px(x), 0, px(b["y"]))
            pulse = (0.80 if self.reduced
                     else 0.65 + 0.35 * math.sin(self.t * 2.2 + b["phase"] * 6.28))
            b["node"].setColor(0.72, 0.93, 1.0, pulse)

    # ------------------------------------------------------------------ skip
    def boot_budget(self):
        """Spare milliseconds this phase can spend on boot work.

        Under vsync a frame is 16.6 ms and the intro itself costs about 4 ms,
        so roughly 10 ms of work still lands inside one frame without a
        dropped refresh.  The wordmark phases therefore take only true icons
        (estimate <= 6.5 ms, i.e. small and flat PNGs; a real decode is 4.6
        to 6 ms for those and icon estimates can still be about 2x low, so this
        keeps even a mis-stimated one inside one frame).  The black screen
        has nothing to show yet and the loading screen is already reporting
        progress, so those take anything.
        """
        if self.phase in ("black", "loading", "cover"):
            return 12.0, True
        return 6.5, False

    def skip(self):
        """Jump to the end of the intro.  Remaining boot work still runs.

        If the game is still loading, the skip lands on the loading screen
        with the bar full: the work has to happen somewhere, and a frozen
        wipe would look broken.  Once the queue is empty it cuts straight to
        the water wipe.
        """
        if self.done or not self._built:
            return
        if self.phase in ("cover", "reveal"):
            return
        if self.t < self._durations()["skip_after"]:
            return
        self._stop_sting()
        self._bar = 1.0
        self._skipped = True
        if self.game.boot_progress() < 0.999:
            self._to("loading")
        else:
            self._to("cover")