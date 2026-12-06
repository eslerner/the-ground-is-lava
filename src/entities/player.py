"""Module for the Player character class."""

import pygame

from config.configs import PlayerConfig
from controls.device_utils import is_touch_event
from controls.touch_controls import TouchControls
from entities.pose import PlayerPose
from entities.states import AnimationState, HurtState, JumpState
from ui.hud import HeadsUpDisplay


class Player:
    """Class to instantiate a player in the game."""

    def __init__(self, x: float, y: float, config: dict, *, is_mobile: bool = False):
        """Initialize player position, configuration, sub-states, and HUD."""
        self.config = PlayerConfig.from_dict(config, x, y)
        self.pos = self.config.spawn_pos.copy()
        self.touch = TouchControls(enabled=is_mobile)

        # Sub-states & UI
        sprite_size = (self.config.radius * 2, self.config.radius * 2)
        self.anim = AnimationState(sprite_size, self.config.crouching_height)
        self.jump = JumpState(self.config.gravity, self.config.jump_power)
        self.hurt_state = HurtState()
        self.hud = HeadsUpDisplay(is_mobile=is_mobile)

    @property
    def is_mobile(self) -> bool:
        """Return True when playing with touch controls (phone/tablet)."""
        return self.touch.enabled

    @property
    def is_crouching(self) -> bool:
        """True while ducking (desktop only, and never mid-jump)."""
        return self.anim.is_crouching

    @property
    def ground_y(self) -> float:
        """The y of the player's feet when standing on the ground."""
        return self.config.spawn_pos.y + self.config.radius

    def pose(self) -> PlayerPose:
        """Where the player is and how they look right now."""
        return PlayerPose(
            x=round(self.pos.x, 1),
            z=round(self.jump.z, 1),
            crouching=self.anim.is_crouching,
            facing_right=self.anim.facing_right,
            frame=self.anim.frame_index,
            visible=not self.hurt_state.is_hurt or self.hurt_state.flash_visible,
        )

    def hitbox(self) -> pygame.Rect:
        """The area lava must touch to hit the player.

        Feet stay on the ground line (lifted by any jump); crouching lowers
        the top to the crouch sprite's height, so flying lava passes over.
        """
        width = self.config.standing_height
        height = (
            self.config.crouching_height
            if self.is_crouching
            else self.config.standing_height
        )
        feet_y = self.pos.y + self.config.radius - self.jump.z
        return pygame.Rect(
            self.pos.x - self.config.radius, feet_y - height, width, height
        )

    @property
    def lives(self) -> int:
        """Return current player lives from the HUD."""
        return self.hud.lives

    def enable_mobile_mode(self) -> None:
        """Switch player and HUD into phone/touch mode (touch to jump, no crouch)."""
        self.touch.enabled = True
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
        """Handle jump keys and touch input (drag left half to move, touch right to jump)."""
        if is_touch_event(event):
            self.enable_mobile_mode()

        # Always track fingers, even while hurt, so a lifted finger is never
        # left "held" and steering the player after they recover.
        touch_jump = self.touch.handle_event(event)
        if self.hurt_state.is_hurt:
            return

        if touch_jump or (event.type == pygame.KEYDOWN and event.key == pygame.K_w):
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
        if keys[pygame.K_a]:  # Left
            move_dir -= 1
        if keys[pygame.K_d]:  # Right
            move_dir += 1
        move_dir = max(-1, min(1, move_dir + self.touch.move_dir))

        speed = self.config.speed
        if is_crouching:
            speed *= self.config.crouch_speed_ratio
        self.pos.x += move_dir * speed * dt
        self.anim.update(dt, move_dir, is_crouching)

        if self.jump.update(dt):
            self.pos.y = self.config.spawn_pos.y

    def draw(self, screen):
        """Draw the player, hiding intermittently if hurt to create a flash effect."""
        pose = self.pose()
        if not pose.visible:
            return
        frame = self.anim.get_current_frame()
        screen.blit(frame, pose.rect(frame, self.ground_y))

    def draw_hud(self, screen):
        """Delegate HUD rendering to HeadsUpDisplay."""
        self.hud.draw(screen)

    def reset(self):
        """Reset player position, states, and HUD lives for a new round."""
        self.pos.update(self.config.spawn_pos)
        self.jump.reset()
        self.hurt_state = HurtState()
        self.touch.reset()
        self.hud.reset()
