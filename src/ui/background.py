"""The 8-bit backdrop: a molten volcano sky over cratered ash ground.

Painted once at low resolution with hard-edged shapes and checkerboard
dithering, then scaled up without smoothing so every art pixel is a crisp
pixel_scale x pixel_scale block.
"""

import random

import pygame

from config.configs import BackgroundConfig


class Background:
    """A pre-rendered scene, blitted under everything else each frame."""

    def __init__(
        self,
        size: tuple[int, int],
        horizon_y: int,
        config: BackgroundConfig | None = None,
    ) -> None:
        self.config = config or BackgroundConfig()
        scale = self.config.pixel_scale
        low_res = (size[0] // scale, size[1] // scale)
        painter = PixelArtPainter(low_res, horizon_y // scale, self.config)
        self.surface = pygame.transform.scale(painter.paint(), size)
        self._horizon_y = horizon_y // scale * scale

    @property
    def horizon_y(self) -> int:
        """Screen y where the sky meets the ground (snapped to the art grid)."""
        return self._horizon_y

    def draw(self, screen: pygame.Surface) -> None:
        """Draw the scene over the whole screen."""
        screen.blit(self.surface, (0, 0))


class PixelArtPainter:
    """Paints the scene onto a small canvas, one art pixel per canvas pixel."""

    def __init__(
        self, size: tuple[int, int], horizon: int, config: BackgroundConfig
    ) -> None:
        self.canvas = pygame.Surface(size)
        self.horizon = horizon
        self.config = config
        self.rng = random.Random(config.seed)
        x, y, w, h = config.text_area
        scale = config.pixel_scale
        self.text_area = pygame.Rect(x // scale, y // scale, w // scale, h // scale)

    def paint(self) -> pygame.Surface:
        """Paint sky, volcanoes and ground, back to front."""
        self.paint_sky()
        self.paint_embers()
        self.paint_far_ridge()
        width = self.canvas.get_width()
        # A small volcano at the left edge and a big one at the right,
        # leaving the middle (behind the menu text) calm and dark.
        self.paint_volcano(
            peak=(width * 10 // 100, self.horizon * 55 // 100), half_base=48
        )
        self.paint_volcano(
            peak=(width * 90 // 100, self.horizon * 30 // 100), half_base=72
        )
        self.paint_ground()
        self.paint_craters()
        return self.canvas

    # --- Sky -------------------------------------------------------------------

    def paint_sky(self) -> None:
        """Horizontal colour bands, dithered where they meet."""
        bands = self.config.sky.bands
        width = self.canvas.get_width()
        band_height = self.horizon / len(bands)
        for y in range(self.horizon):
            index = min(int(y / band_height), len(bands) - 1)
            color = bands[index]
            next_color = bands[min(index + 1, len(bands) - 1)]
            near_next = y - index * band_height >= band_height - 2
            for x in range(width):
                use_next = near_next and (x + y) % 2 == 0
                self.canvas.set_at((x, y), next_color if use_next else color)

    def paint_embers(self) -> None:
        """Sparks drifting in the sky, kept out of the menu's text area."""
        sky = self.config.sky
        width = self.canvas.get_width()
        for _ in range(45):
            point = (self.rng.randrange(width), self.rng.randrange(4, self.horizon - 8))
            if not self.text_area.collidepoint(point):
                color = sky.lava_hot if self.rng.random() < 0.3 else sky.lava
                self.canvas.set_at(point, color)

    def paint_far_ridge(self) -> None:
        """A jagged, distant mountain line along the horizon."""
        width = self.canvas.get_width()
        points = [(0, self.horizon)]
        height = 8
        for x in range(0, width + 8, 8):
            height = max(4, min(16, height + self.rng.choice((-3, -2, 2, 3))))
            points += [(x, self.horizon - height), (x + 4, self.horizon - height)]
        points.append((width, self.horizon))
        pygame.draw.polygon(self.canvas, self.config.sky.far_ridge, points)

    # --- Volcano ---------------------------------------------------------------

    def paint_volcano(self, peak: tuple[int, int], half_base: int) -> None:
        """A stepped cone with a glowing crater, lava streams and a smoke plume."""
        sky = self.config.sky
        peak_x, peak_y = peak
        crater = max(3, half_base // 8)
        left = (peak_x - half_base, self.horizon)
        right = (peak_x + half_base, self.horizon)
        cone = [left, (peak_x - crater, peak_y), (peak_x + crater, peak_y), right]
        pygame.draw.polygon(self.canvas, sky.volcano, cone)
        # Lit (left) face: the slope from the crater's left lip down.
        lit = [
            left,
            (peak_x - crater, peak_y),
            (peak_x - crater // 2, peak_y),
            (peak_x - half_base // 3, self.horizon),
        ]
        pygame.draw.polygon(self.canvas, sky.volcano_lit, lit)

        self.paint_smoke(peak_x, peak_y, crater)
        pygame.draw.rect(
            self.canvas, sky.lava, (peak_x - crater, peak_y - 1, crater * 2 + 1, 2)
        )
        pygame.draw.rect(self.canvas, sky.lava_hot, (peak_x - 1, peak_y - 1, 3, 1))
        for drift in (-1, 1):
            self.paint_lava_stream(peak_x + drift * (crater - 1), peak_y + 1, drift)

    def paint_lava_stream(self, x: int, y: int, drift: int) -> None:
        """A zig-zag flow running down a slope, with a hot core."""
        sky = self.config.sky
        while y < self.horizon - 1:
            length = self.rng.randint(2, 4)
            pygame.draw.line(self.canvas, sky.lava, (x, y), (x, y + length))
            if self.rng.random() < 0.5:
                self.canvas.set_at((x, y + length // 2), sky.lava_hot)
            y += length
            x += drift * self.rng.randint(1, 2)
            if self.text_area.collidepoint(x, y):
                return

    def paint_smoke(self, x: int, y: int, size: int) -> None:
        """Blocky puffs rising and leaning away from the crater."""
        smoke = self.config.sky.smoke
        for step in range(5):
            radius = size + step
            centre = (x + step * 2, y - 3 - step * (radius + 1))
            if centre[1] - radius < 0:
                break
            pygame.draw.circle(self.canvas, smoke, centre, radius)

    # --- Ground ----------------------------------------------------------------

    def paint_ground(self) -> None:
        """Ash ground with speckled texture and a dark edge at the horizon."""
        ground = self.config.ground
        width, height = self.canvas.get_size()
        self.canvas.fill(ground.base, (0, self.horizon, width, height - self.horizon))
        pygame.draw.line(
            self.canvas, ground.shade, (0, self.horizon), (width, self.horizon)
        )
        for _ in range(width * (height - self.horizon) // 6):
            x = self.rng.randrange(width - 1)
            y = self.rng.randrange(self.horizon + 1, height)
            color = ground.shade if self.rng.random() < 0.6 else ground.highlight
            # Two-pixel streaks read as layered rock rather than noise.
            self.canvas.set_at((x, y), color)
            self.canvas.set_at((x + 1, y), color)

    def paint_craters(self) -> None:
        """Craters, smaller towards the horizon; a few hold dull molten glow."""
        height = self.canvas.get_height()
        placed: list[pygame.Rect] = []
        for _ in range(self.config.crater_count * 20):
            if len(placed) >= self.config.crater_count:
                break
            y = self.rng.randrange(self.horizon + 5, height - 3)
            depth = (y - self.horizon) / (height - self.horizon)
            radius_x = int(3 + depth * 12)
            radius_y = max(2, radius_x * 2 // 5)
            x = self.rng.randrange(radius_x + 1, self.canvas.get_width() - radius_x - 1)
            bounds = pygame.Rect(0, 0, radius_x * 2 + 3, radius_y * 2 + 3)
            bounds.center = (x, y)
            if bounds.bottom >= height or bounds.collidelist(placed) != -1:
                continue
            placed.append(bounds.inflate(4, 2))
            self.paint_crater(bounds, molten=len(placed) % 4 == 0)

    def paint_crater(self, bounds: pygame.Rect, *, molten: bool) -> None:
        """A lit rim, a dark bowl, a shadowed back wall, and maybe a glow."""
        ground = self.config.ground
        pygame.draw.ellipse(self.canvas, ground.rim, bounds)
        bowl = bounds.inflate(-2, -2)
        pygame.draw.ellipse(self.canvas, ground.crater, bowl)
        floor = bowl.inflate(-2, -2).move(0, 1)
        floor.height = max(1, floor.height - 1)
        pygame.draw.ellipse(self.canvas, ground.crater_floor, floor)
        if molten and floor.width >= 6:
            glow = pygame.Rect(0, 0, floor.width // 3, max(1, floor.height // 2))
            glow.center = floor.center
            pygame.draw.ellipse(self.canvas, ground.glow, glow)
