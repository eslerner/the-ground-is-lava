"""main.py to run main game loop"""

import pygame


# tuning constants
JUMP_POWER = 520.0  # initial upward velocity (pixels/second)
GRAVITY = -1400.0   # gravity (pixels/second^2), negative pulls z back down

def init():
    pygame.init()
    screen = pygame.display.set_mode((1280, 720))
    clock = pygame.time.Clock()

    center_width, center_height = screen.get_width() / 2, screen.get_height() / 2
    height_offset = center_height * 0.33

    state = {
        "running": True,
        "dt": 0.0,
        "player_pos": pygame.Vector2(center_width, center_height + height_offset),
        "jump_z": 0.0,
        "jump_vel": 0.0,
        "is_jumping": False,
    }

    return screen, clock, state


def handle_events(state):
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            state["running"] = False
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_w and not state["is_jumping"]:
            state["is_jumping"] = True
            state["jump_vel"] = JUMP_POWER


def update(state):
    dt = state["dt"]
    keys = pygame.key.get_pressed()
    if keys[pygame.K_w] and not state["is_jumping"]:  # up
        state["player_pos"].y -= 300 * dt

    if keys[pygame.K_a]:  # left
        state["player_pos"].x -= 300 * dt
    if keys[pygame.K_d]:  # right
        state["player_pos"].x += 300 * dt

    if state["is_jumping"]:
        state["jump_vel"] += GRAVITY * dt
        state["jump_z"] += state["jump_vel"] * dt
        if state["jump_z"] <= 0:
            state["jump_z"] = 0.0
            state["jump_vel"] = 0.0
            state["is_jumping"] = False


def draw(screen, state):
    screen.fill("black")
    center_height = screen.get_height() / 2
    pygame.draw.rect(screen, "darkgrey", pygame.Rect(0, center_height, screen.get_width(), center_height))

    draw_pos = state["player_pos"].copy()
    draw_pos.y -= state["jump_z"]
    pygame.draw.circle(screen, "red", draw_pos, 40)
    pygame.display.flip()


def main():
    screen, clock, state = init()

    while state["running"]:
        handle_events(state)
        update(state)
        draw(screen, state)

        state["dt"] = clock.tick(60) / 1000  # fps

    pygame.quit()


if __name__ == "__main__":
    main()
