"""Module for the Player character class."""

import pygame

from configs import PlayerConfig
from hud import HeadsUpDisplay
from states import AnimationState, HurtState, JumpState


class Player:
    """Class to instantiate a player in the game."""

    def __init__(self, x: float, y: float, config: dict, *, is_mobile: bool = False):
        """Initialize player position, configuration, sub-states, and HUD."""
        self.config = PlayerConfig.from_dict(config, x, y)
        self.pos = self.config.spawn_pos.copy()
        self.is_mobile = is_mobile

        # Sub-states & UI
        sprite_size = (self.config.radius * 2, self.config.radius * 2)
        self.anim = AnimationState(sprite_size)
        self.jump = JumpState(self.config.gravity, self.config.jump_power)
        self.hurt_state = HurtState()
        self.hud = HeadsUpDisplay(is_mobile=is_mobile)

    @property
    def lives(self) -> int:
        """Return current player lives from the HUD."""
        return self.hud.lives

    def enable_mobile_mode(self) -> None:
        """Switch player and HUD into phone/touch mode without crouching."""
        self.is_mobile = True
        self.hud.is_mobile = True

    def take_hit(self):
        """Trigger hurt state, lose a life, and reset position."""
        if self.hurt_state.is_hurt:
            return

        self.hud.lose_life()
        self.hurt_state.trigger()

        # Reset position and jump state
        self.pos.update(self.config.spawn_pos)
        self.jump.reset()

    def handle_event(self, event):
        """Handle individual Pygame events (like jump and touch triggers)."""
        if self.hurt_state.is_hurt:
            return

        if event.type == pygame.FINGERDOWN:
            self.enable_mobile_mode()
            self.jump.trigger()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_w:
            self.jump.trigger()
        elif self.is_mobile and event.type == pygame.MOUSEBUTTONDOWN:
            self.jump.trigger()

    def update(self, dt: float):
        """Update continuous movement, jump physics, and hurt timers."""
        self.hurt_state.update(dt)
        if self.hurt_state.is_hurt:
            return  # Freeze movement while hurt

        keys = pygame.key.get_pressed()
        is_crouching = (
            not self.is_mobile and keys[pygame.K_s] and not self.jump.is_jumping
        )

        move_dir = 0
        if not is_crouching:
            if keys[pygame.K_a]:  # Left
                move_dir -= 1
            if keys[pygame.K_d]:  # Right
                move_dir += 1

        self.pos.x += move_dir * self.config.speed * dt
        self.anim.update(dt, move_dir, is_crouching)

        if self.jump.update(dt):
            self.pos.y = self.config.spawn_pos.y

    def draw(self, screen):
        """Draw the player, hiding intermittently if hurt to create a flash effect."""
        if self.hurt_state.is_hurt and not self.hurt_state.flash_visible:
            return

        draw_pos = self.pos.copy()
        draw_pos.y -= self.jump.z

        frame = self.anim.get_current_frame()
        foot_y = int(draw_pos.y + self.config.radius)
        rect = frame.get_rect(midbottom=(int(draw_pos.x), foot_y))
        screen.blit(frame, rect)

    def draw_hud(self, screen):
        """Delegate HUD rendering to HeadsUpDisplay."""
        self.hud.draw(screen)

    def reset(self):
        """Reset player position, states, and HUD lives for a new round."""
        self.pos.update(self.config.spawn_pos)
        self.jump.reset()
        self.hurt_state = HurtState()
        self.hud.reset()
