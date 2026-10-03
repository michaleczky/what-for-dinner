import pygame
import sys
import math
import array

# 1. Initialize Pygame & Window
pygame.init()

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 450
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption("Pong - Python + Pygame")

# Clock for controlling FPS
clock = pygame.time.Clock()

# Colors (R, G, B)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
DARK_GRAY = (50, 50, 50)
GRAY = (120, 120, 120)

# Fonts (monospace for a retro terminal look)
MONO = "dejavusansmono,liberationmono,couriernew,courier,monospace"
font = pygame.font.SysFont(MONO, 30)
title_font = pygame.font.SysFont(MONO, 64, bold=True)
menu_font = pygame.font.SysFont(MONO, 40)

# Menu options shown on the start screen
menu_items = ["Start Game", "Exit"]
selected_item = 0

# Score required to win the game
WIN_SCORE = 12

# -------------------------------------------------------------
# SOUND EFFECTS (procedurally generated, no asset files needed)
# -------------------------------------------------------------
SAMPLE_RATE = 22050

def _make_sound(freq, duration, volume=0.4, decay=True):
    """Build a short square-wave blip; returns a pygame Sound or None."""
    if not pygame.mixer.get_init():
        return None
    n_frames = int(SAMPLE_RATE * duration)
    samples = array.array("h")  # signed 16-bit
    for i in range(n_frames):
        phase = 2 * math.pi * freq * i / SAMPLE_RATE
        sample = 1 if math.sin(phase) >= 0 else -1
        if decay:
            sample *= 1 - i / n_frames
        samples.append(int(sample * volume * 32767))
    try:
        return pygame.sndarray.make_sound(samples)
    except (pygame.error, ValueError):
        return None

# Try to init the mixer as mono; if it fails, the game runs silently.
# pygame.init() may have already started a stereo mixer, so quit first.
try:
    if pygame.mixer.get_init():
        pygame.mixer.quit()
    pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=1, buffer=512)
    _mixer_ok = pygame.mixer.get_init() is not None
except pygame.error:
    _mixer_ok = False

if _mixer_ok:
    snd_wall = _make_sound(330, 0.05)
    snd_paddle = _make_sound(220, 0.06)
    snd_score = _make_sound(440, 0.25)
    snd_win = _make_sound(660, 0.5)
else:
    snd_wall = snd_paddle = snd_score = snd_win = None


def play(sound):
    """Play a sound, ignoring None / mixer failures."""
    if sound is not None:
        try:
            sound.play()
        except pygame.error:
            pass

# -------------------------------------------------------------
# START SCREEN
# -------------------------------------------------------------
def show_start_screen():
    global selected_item
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_UP:
                    selected_item = (selected_item - 1) % len(menu_items)
                elif event.key == pygame.K_DOWN:
                    selected_item = (selected_item + 1) % len(menu_items)
                elif event.key == pygame.K_RETURN:
                    return menu_items[selected_item] == "Start Game"

        screen.fill(BLACK)

        # Title
        title = title_font.render("PY-PONG", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 120))
        screen.blit(title, title_rect)

        # Menu items
        for i, item in enumerate(menu_items):
            color = WHITE if i == selected_item else GRAY
            text = menu_font.render(item, True, color)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 250 + i * 70))
            screen.blit(text, text_rect)

        # Controls
        controls = [
            "P1: W / S      P2: Up / Down",
            "Space: Pause   X: Back to Title",
        ]
        for i, line in enumerate(controls):
            text = font.render(line, True, DARK_GRAY)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 360 + i * 35))
            screen.blit(text, text_rect)

        # Hint
        hint = font.render("Up/Down to select  -  Enter to confirm", True, DARK_GRAY)
        hint_rect = hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT - 25))
        screen.blit(hint, hint_rect)

        pygame.display.flip()
        clock.tick(60)


# -------------------------------------------------------------
# WINNER SCREEN
# -------------------------------------------------------------
def show_winner_screen(winner):
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                return

        screen.fill(BLACK)

        text = title_font.render(f"{winner} Wins!", True, WHITE)
        screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40)))

        hint = font.render("Press any key to return to title...", True, DARK_GRAY)
        screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40)))

        pygame.display.flip()
        clock.tick(60)


# -------------------------------------------------------------
# MAIN FLOW: title screen -> game -> back to title on X
# -------------------------------------------------------------
while True:
    # Show the start screen; exit if the player chose Exit
    if not show_start_screen():
        pygame.quit()
        sys.exit()

    # Reset Game Objects using Pygame Rects (x, y, width, height)
    player1 = pygame.Rect(30, SCREEN_HEIGHT // 2 - 40, 15, 80)
    player2 = pygame.Rect(SCREEN_WIDTH - 45, SCREEN_HEIGHT // 2 - 40, 15, 80)
    ball = pygame.Rect(SCREEN_WIDTH // 2 - 6, SCREEN_HEIGHT // 2 - 6, 12, 12)

    # Physics Variables
    paddle_speed = 7
    ball_speed_x = 5
    ball_speed_y = 5

    # Scores
    score_p1 = 0
    score_p2 = 0

    # State flags
    paused = False
    in_game = True
    winner = None

    # Game Loop
    while in_game:
        # -------------------------------------------------------------
        # 2. EVENT HANDLING
        # -------------------------------------------------------------
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    paused = not paused
                elif event.key == pygame.K_x:
                    # Return to the title screen
                    in_game = False

        # -------------------------------------------------------------
        # 3. PHYSICS & UPDATES (skipped while paused)
        # -------------------------------------------------------------
        if not paused and in_game:
            # Keyboard State (Continuous holding check)
            keys = pygame.key.get_pressed()

            # Player 1 Controls (W / S)
            if keys[pygame.K_w] and player1.top > 10:
                player1.y -= paddle_speed
            if keys[pygame.K_s] and player1.bottom < SCREEN_HEIGHT - 10:
                player1.y += paddle_speed

            # Player 2 Controls (UP / DOWN)
            if keys[pygame.K_UP] and player2.top > 10:
                player2.y -= paddle_speed
            if keys[pygame.K_DOWN] and player2.bottom < SCREEN_HEIGHT - 10:
                player2.y += paddle_speed

            ball.x += ball_speed_x
            ball.y += ball_speed_y

            # Top and Bottom Wall Bounce
            if ball.top <= 0 or ball.bottom >= SCREEN_HEIGHT:
                ball_speed_y *= -1
                play(snd_wall)

            # Paddle Collisions using Pygame's built-in colliderect
            if ball.colliderect(player1) and ball_speed_x < 0:
                ball_speed_x *= -1
                play(snd_paddle)
            if ball.colliderect(player2) and ball_speed_x > 0:
                ball_speed_x *= -1
                play(snd_paddle)

            # Reset Ball on Miss & Update Scores
            if ball.left <= 0:
                score_p2 += 1
                ball.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
                ball_speed_x = 5
                if score_p2 >= WIN_SCORE:
                    in_game = False
                    winner = "Player 2"
                    play(snd_win)
                else:
                    play(snd_score)

            if ball.right >= SCREEN_WIDTH:
                score_p1 += 1
                ball.center = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
                ball_speed_x = -5
                if score_p1 >= WIN_SCORE:
                    in_game = False
                    winner = "Player 1"
                    play(snd_win)
                else:
                    play(snd_score)

        # -------------------------------------------------------------
        # 4. RENDERING
        # -------------------------------------------------------------
        screen.fill(BLACK)

        # Draw Center Dashed Line
        for y in range(10, SCREEN_HEIGHT, 30):
            pygame.draw.rect(screen, DARK_GRAY, (SCREEN_WIDTH // 2 - 2, y, 4, 15))

        # Render Scores
        p1_text = font.render(str(score_p1), True, WHITE)
        p2_text = font.render(str(score_p2), True, WHITE)
        screen.blit(p1_text, (SCREEN_WIDTH // 4, 20))
        screen.blit(p2_text, (3 * SCREEN_WIDTH // 4, 20))

        # Draw Paddles & Ball
        pygame.draw.rect(screen, WHITE, player1)
        pygame.draw.rect(screen, WHITE, player2)
        pygame.draw.ellipse(screen, WHITE, ball)

        # Pause overlay drawn last so it sits on top of the game
        if paused:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 120))
            screen.blit(overlay, (0, 0))
            text = title_font.render("PAUSED", True, WHITE)
            screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)))

        # Update Display & Cap Frame Rate at 60 FPS
        pygame.display.flip()
        clock.tick(60)

    # If someone won, show the winner screen before returning to the title
    if winner is not None:
        show_winner_screen(winner)