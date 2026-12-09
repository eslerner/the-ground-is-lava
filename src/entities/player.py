"""Module for the Player character class."""

import pygame

from config.configs import HudConfig, MobileTouchZonesConfig, PlayerConfig
from controls.device_utils import is_finger_down_event
from controls.touch_controls import MobileTouchControls
from entities.pose import PlayerPose
from entities.states import HurtFlashState, JumpState, PlayerAnimationState
from ui.hud import HeadsUpDisplay


class Player:
    """Class to instantiate a player in the game."""

    def __init__(self, x: float, y: float, config: dict, *, is_mobile: bool = False):
        """Initialize player position, configuration, sub-states, and HUD."""
        self.config = PlayerConfig.from_dict(config, x, y)
        self.pos = self.config.spawn_pos.copy()
        touch_zones = MobileTouchZonesConfig()
        self.touch_controls = MobileTouchControls(enabled=is_mobile, zones=touch_zones)

        # Sub-states & UI
        sprite_size = (self.config.radius * 2, self.config.radius * 2)
        self.animation = PlayerAnimationState(sprite_size, self.config.crouching_height)
        self.jump_state = JumpState(self.config.gravity, self.config.jump_power)
        self.hurt_state = HurtFlashState()
        self.hud = HeadsUpDisplay(
            HudConfig(), is_mobile=is_mobile, touch_zones=touch_zones
        )

    @property
    def is_mobile(self) -> bool:
        """Return True when playing with touch controls (phone/tablet)."""
        return self.touch_controls.enabled

    @property
    def is_crouching(self) -> bool:
        """True while ducking (S key or a held crouch touch; never mid-jump)."""
        return self.animation.is_crouching

    @property
    def ground_y(self) -> float:
        """The y of the player's feet when standing on the ground."""
        return self.config.spawn_pos.y + self.config.radius

    def current_pose(self) -> PlayerPose:
        """Where the player is and how they look right now."""
        return PlayerPose(
            x=round(self.pos.x, 1),
            z=round(self.jump_state.z, 1),
            crouching=self.animation.is_crouching,
            facing_right=self.animation.facing_right,
            frame=self.animation.frame_index,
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
        feet_y = self.pos.y + self.config.radius - self.jump_state.z
        return pygame.Rect(
            self.pos.x - self.config.radius, feet_y - height, width, height
        )

    @property
    def lives(self) -> int:
        """Return current player lives from the HUD."""
        return self.hud.lives

    def switch_to_touch_controls(self) -> None:
        """Switch player and HUD into phone/touch mode (touch to jump and crouch)."""
        self.touch_controls.enabled = True
        self.hud.is_mobile = True

    def lose_life_and_respawn(self):
        """Trigger hurt state, lose a life, and reset position."""
        if self.hurt_state.is_hurt:
            return

        self.hud.lose_life()
        self.hurt_state.start_hurt_flash()

        # Reset position and jump state
        self.pos.update(self.config.spawn_pos)
        self.jump_state.land_on_ground()

    def handle_gameplay_input(self, event):
        """Handle jump keys and touch input (drag left to move, right to jump/crouch)."""
        if is_finger_down_event(event):
            self.switch_to_touch_controls()

        # Always track fingers, even while hurt, so a lifted finger is never
        # left "held" and steering the player after they recover.
        touch_jump = self.touch_controls.handle_touch_event_and_detect_jump(event)
        if self.hurt_state.is_hurt:
            return

        if touch_jump or (event.type == pygame.KEYDOWN and event.key == pygame.K_w):
            self.jump_state.start_jump()

    def update(self, dt: float):
        """Update continuous movement, jump physics, and hurt timers."""
        self.hurt_state.update(dt)
        if self.hurt_state.is_hurt:
            return  # Freeze movement while hurt

        keys = pygame.key.get_pressed()
        is_crouch_requested = keys[pygame.K_s] or self.touch_controls.is_crouch_held
        is_crouching = is_crouch_requested and not self.jump_state.is_jumping

        move_dir = 0
        if keys[pygame.K_a]:  # Left
            move_dir -= 1
        if keys[pygame.K_d]:  # Right
            move_dir += 1
        move_dir = max(-1, min(1, move_dir + self.touch_controls.steering_direction))

        speed = self.config.speed
        if is_crouching:
            speed *= self.config.crouch_speed_ratio
        self.pos.x += move_dir * speed * dt
        self.animation.update(dt, move_dir, is_crouching)

        if self.jump_state.advance_and_check_landed(dt):
            self.pos.y = self.config.spawn_pos.y

    def draw(self, screen):
        """Draw the player, hiding intermittently if hurt to create a flash effect."""
        pose = self.current_pose()
        if not pose.visible:
            return
        frame = self.animation.get_current_frame()
        screen.blit(frame, pose.sprite_rect_on_ground(frame, self.ground_y))

    def draw_hud(self, screen):
        """Delegate HUD rendering to HeadsUpDisplay."""
        self.hud.draw(screen)

    def reset_for_new_game(self):
        """Reset player position, states, and HUD lives for a new round."""
        self.pos.update(self.config.spawn_pos)
        self.jump_state.land_on_ground()
        self.hurt_state = HurtFlashState()
        self.touch_controls.release_all_pointers()
        self.hud.reset_for_new_game()
