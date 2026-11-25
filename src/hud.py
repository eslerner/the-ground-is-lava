from pathlib import Path

import pygame


class HeadsUpDisplay:
    def __init__(self):
        base_dir = Path(__file__).resolve().parent.parent
        heart_path = base_dir / "assets" / "images" / "heart.png"

        raw_heart = pygame.image.load(heart_path).convert_alpha()
        self.heart_img = pygame.transform.smoothscale(raw_heart, (28, 28))

        self.empty_heart_img = self.heart_img.copy()
        self.empty_heart_img.set_alpha(80)
