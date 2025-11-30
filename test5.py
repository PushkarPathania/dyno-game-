# gesture_dino_game_upgraded.py
import pygame
import random
import cv2
from cvzone.HandTrackingModule import HandDetector
import threading
import os

# === Global Flags ===
gesture_jump = False
game_active = True # Controls both game and hand detection threads

# === Sound Setup ===
pygame.mixer.init()
# Ensure these sound files exist in the same directory as your script
try:
    jump_sound = pygame.mixer.Sound("jump.mp3")
    # Renamed 'score.mp3' for clarity to signify a *new high score* sound
    # If you want a sound for every point, you'd load a separate 'point.mp3' here.
    high_score_achieved_sound = pygame.mixer.Sound("score.mp3") # Assuming score.mp3 is for high score
    crash_sound = pygame.mixer.Sound("crash.mp3")
except pygame.error as e:
    print(f"Could not load sound files: {e}")
    # Create dummy sounds to prevent crashes if files are missing
    jump_sound = pygame.mixer.Sound(pygame.sndarray.make_sound([[0]]))
    high_score_achieved_sound = pygame.mixer.Sound(pygame.sndarray.make_sound([[0]]))
    crash_sound = pygame.mixer.Sound(pygame.sndarray.make_sound([[0]]))


# === High Score Persistence ===
SCORE_FILE = "highscore.txt"

def load_high_score():
    """Loads the high score from a file."""
    if not os.path.exists(SCORE_FILE):
        # Create the file if it doesn't exist and return 0
        with open(SCORE_FILE, 'w') as f:
            f.write("0")
        return 0
    try:
        with open(SCORE_FILE, 'r') as f:
            content = f.read().strip()
            if content.isdigit(): # Ensure content is a valid number
                return int(content)
            else:
                print(f"Warning: High score file contains non-integer data: '{content}'. Resetting to 0.")
                return 0 # Invalid content, reset high score
    except ValueError:
        print("Error converting high score to integer. File might be corrupted. Resetting to 0.")
        return 0
    except Exception as e:
        print(f"Error loading high score: {e}. Resetting to 0.")
        return 0

def save_high_score(score):
    """Saves the high score to a file."""
    try:
        with open(SCORE_FILE, 'w') as f:
            f.write(str(score))
    except Exception as e:
        print(f"Error saving high score: {e}")

# === Hand Detection Thread ===
def hand_detection():
    global gesture_jump, game_active
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open camera. Gesture control disabled.")
        game_active = False # Signal game to exit if camera isn't available
        return

    detector = HandDetector(detectionCon=0.8, maxHands=1)

    while game_active:
        success, img = cap.read()
        if not success:
            print("Warning: Failed to read frame from camera.")
            # If camera fails repeatedly, consider setting game_active = False
            continue

        img = cv2.flip(img, 1)
        hands, _ = detector.findHands(img, draw=False)

        if hands:
            fingers = detector.fingersUp(hands[0])
            # Check if only the index finger is up for the jump gesture
            if fingers == [0, 1, 0, 0, 0]: # [Thumb, Index, Middle, Ring, Pinky]
                gesture_jump = True
            else:
                gesture_jump = False
        else:
            gesture_jump = False # No hands detected

        status = "JUMP!" if gesture_jump else "Ready"
        color = (0, 255, 0) if gesture_jump else (0, 0, 255)
        cv2.putText(img, f"Gesture: {status}", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        cv2.imshow("Gesture Control", img)
        if cv2.waitKey(1) & 0xFF == ord('q'): # Allow quitting hand detection window with 'q'
            game_active = False # Signal both threads to terminate
            break

    cap.release()
    cv2.destroyAllWindows()
    print("Hand detection thread terminated.")

# === Game Code ===
def run_game():
    global game_active # Declare global to modify
    pygame.init()
    WIN_WIDTH, WIN_HEIGHT = 1000, 500
    win = pygame.display.set_mode((WIN_WIDTH, WIN_HEIGHT))
    pygame.display.set_caption("Gesture Controlled Dino Game")

    clock = pygame.time.Clock()
    GROUND_HEIGHT = 80
    GROUND_Y = WIN_HEIGHT - GROUND_HEIGHT

    SKY_DAY = (135, 206, 235)
    SKY_NIGHT = (25, 25, 112)
    GROUND_COLOR = (222, 184, 135)
    RED, GREEN, WHITE, BLACK = (220, 60, 60), (60, 180, 60), (255, 255, 255), (30, 30, 30)

    # Dino drawing functions (unchanged, but moved here for self-containment if desired)
    def create_dino():
        surface = pygame.Surface((60, 80), pygame.SRCALPHA)
        pygame.draw.rect(surface, (60, 60, 180), (5, 10, 50, 50), border_radius=10)
        pygame.draw.rect(surface, (60, 60, 180), (15, 0, 20, 20), border_radius=5)
        pygame.draw.rect(surface, (60, 60, 180), (40, 30, 15, 30), border_radius=5)
        return surface

    def create_dino_run_frame(leg_state):
        surface = create_dino()
        pygame.draw.rect(surface, (40, 40, 150), (15, 60, 10, 20 if leg_state == 0 else 10))
        pygame.draw.rect(surface, (40, 40, 150), (35, 60, 10, 10 if leg_state == 0 else 20))
        pygame.draw.ellipse(surface, WHITE, (25, 15, 8, 8))
        pygame.draw.ellipse(surface, BLACK, (27, 17, 4, 4))
        return surface

    # Cactus drawing function (unchanged)
    def create_cactus():
        surf = pygame.Surface((30, 60), pygame.SRCALPHA)
        pygame.draw.rect(surf, GREEN, (10, 0, 10, 60))
        pygame.draw.rect(surf, GREEN, (0, 15, 10, 10))
        pygame.draw.rect(surf, GREEN, (20, 25, 10, 10))
        pygame.draw.rect(surf, (40, 120, 40), (8, 0, 14, 5))
        return surf

    # Cloud drawing function (unchanged)
    def create_cloud():
        surf = pygame.Surface((80, 40), pygame.SRCALPHA)
        pygame.draw.ellipse(surf, WHITE, (0, 0, 80, 40))
        return surf

    high_score = load_high_score() # Load high score at game start
    leg_state = 0
    leg_timer = 0
    # Flag to ensure high score sound plays only once per new high score in a session
    high_score_achieved_in_current_game = False

    class Dino:
        def __init__(self):
            self.x = 80
            self.y = GROUND_Y - 80
            self.width = 60
            self.height = 80
            self.is_jumping = False
            self.jump_velocity = 15
            self.gravity = 0.8
            self.velocity = self.jump_velocity
            self.rect = pygame.Rect(self.x, self.y, self.width, self.height)

        def jump(self):
            if not self.is_jumping:
                self.is_jumping = True
                self.velocity = self.jump_velocity
                jump_sound.play()

        def update(self):
            if self.is_jumping:
                self.y -= self.velocity
                self.velocity -= self.gravity
                if self.y >= GROUND_Y - self.height:
                    self.y = GROUND_Y - self.height
                    self.is_jumping = False
            self.rect = pygame.Rect(self.x, self.y, self.width, self.height)

        def draw(self, win):
            nonlocal leg_timer, leg_state
            if not self.is_jumping:
                leg_timer += 1
                if leg_timer % 15 == 0:
                    leg_state = 1 - leg_state
            win.blit(create_dino_run_frame(leg_state), (self.x, self.y))

    class Cactus:
        def __init__(self):
            self.img = create_cactus()
            self.width = self.img.get_width()
            self.height = self.img.get_height()
            self.x = WIN_WIDTH
            self.y = GROUND_Y - self.height
            self.speed = 7
            self.rect = pygame.Rect(self.x, self.y, self.width, self.height)

        def update(self):
            self.x -= self.speed
            self.rect = pygame.Rect(self.x, self.y, self.width, self.height)

        def draw(self, win):
            win.blit(self.img, (self.x, self.y))

        def collide(self, dino):
            return self.rect.colliderect(dino.rect)

    class Cloud:
        def __init__(self):
            self.img = create_cloud()
            self.x = WIN_WIDTH
            self.y = random.randint(50, 200)
            self.speed = random.uniform(1.0, 2.5)

        def update(self):
            self.x -= self.speed

        def draw(self, win):
            win.blit(self.img, (self.x, self.y))

    dino = Dino()
    obstacles = []
    clouds = []
    score = 0
    font = pygame.font.SysFont(None, 36)
    big_font = pygame.font.SysFont(None, 72)
    obstacle_timer = 0
    cloud_timer = 0
    speed_increase_timer = 0
    game_over = False
    day_timer = 0

    run = True
    while run and game_active: # Continue loop only if game_active is True
        sky_color = SKY_DAY if (day_timer // 600) % 2 == 0 else SKY_NIGHT
        win.fill(sky_color)
        pygame.draw.rect(win, GROUND_COLOR, (0, GROUND_Y, WIN_WIDTH, GROUND_HEIGHT))

        for cloud in clouds:
            cloud.update()
            cloud.draw(win)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run = False
                game_active = False # Signal hand detection thread to stop
                save_high_score(high_score) # Save current high score on quit
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and not game_over:
                    dino.jump()
                elif event.key == pygame.K_r and game_over:
                    # Reset game state
                    obstacles.clear()
                    dino = Dino()
                    score = 0
                    obstacle_timer = 0
                    speed_increase_timer = 0
                    game_over = False
                    high_score_achieved_in_current_game = False # Reset flag for new game
                    # No need to load high_score here, it's already updated in the game loop
                    # high_score = load_high_score() # This would re-load from file, better to use in-memory high_score

                elif event.key == pygame.K_ESCAPE:
                    run = False
                    game_active = False # Signal hand detection thread to stop
                    save_high_score(high_score) # Save current high score on quit

        # If hand detection thread has set game_active to False (e.g., camera error, 'q' pressed), exit game loop
        if not game_active:
            run = False # Break out of the game loop

        if not game_over:
            # Handle gesture jump
            # Only jump if gesture is detected AND dino is not already jumping
            if gesture_jump and not dino.is_jumping:
                dino.jump()

            dino.update()
            dino.draw(win)

            obstacle_timer += 1
            if obstacle_timer > random.randint(60, 120):
                obstacles.append(Cactus())
                obstacle_timer = 0

            cloud_timer += 1
            if cloud_timer > 90:
                clouds.append(Cloud())
                cloud_timer = 0

            for cactus in list(obstacles):
                cactus.update()
                cactus.draw(win)
                if cactus.collide(dino):
                    crash_sound.play()
                    game_over = True
                    # Update high_score and save immediately on game over
                    # The high_score is updated continuously below, so we only need to save here.
                    save_high_score(high_score)
                    break # Exit loop if collision detected

                if cactus.x < -cactus.width:
                    obstacles.remove(cactus)
                    score += 1
                    # Update high_score immediately when score changes
                    # This ensures 'high_score' in memory is always the max.
                    if score > high_score:
                        if not high_score_achieved_in_current_game:
                            high_score_achieved_sound.play() # Play sound only once for new high score
                            high_score_achieved_in_current_game = True
                        high_score = score # Update high_score value in memory

            # Remove clouds that are off-screen
            clouds[:] = [c for c in clouds if c.x > -c.img.get_width()]

            speed_increase_timer += 1
            if speed_increase_timer > 300:
                for cactus in obstacles:
                    cactus.speed += 0.5
                speed_increase_timer = 0

            score_text = font.render(f"Score: {score}", True, BLACK)
            win.blit(score_text, (20, 20))

            high_score_text = font.render(f"High Score: {high_score}", True, BLACK)
            win.blit(high_score_text, (20, 60))

            gesture_status = "JUMP!" if gesture_jump else "Ready"
            gesture_color = GREEN if gesture_jump else RED
            gesture_text = font.render(f"Gesture: {gesture_status}", True, gesture_color)
            win.blit(gesture_text, (WIN_WIDTH - 200, 20))

        else: # Game Over state
            game_over_text = big_font.render("GAME OVER", True, RED)
            win.blit(game_over_text, (WIN_WIDTH//2 - game_over_text.get_width()//2, 150))

            final_score_text = font.render(f"Final Score: {score}", True, BLACK)
            win.blit(final_score_text, (WIN_WIDTH//2 - final_score_text.get_width()//2, 230))

            high_score_text = font.render(f"High Score: {high_score}", True, BLACK)
            win.blit(high_score_text, (WIN_WIDTH//2 - high_score_text.get_width()//2, 270))

            restart_text = font.render("Press 'R' to Restart or 'ESC' to Quit", True, BLACK)
            win.blit(restart_text, (WIN_WIDTH//2 - restart_text.get_width()//2, 330))

        pygame.display.update()
        clock.tick(60)
        day_timer += 1

    pygame.quit()
    print("Pygame game loop terminated.")


# === Main ===
if __name__ == "__main__":
    # Start hand detection in a separate thread
    hand_thread = threading.Thread(target=hand_detection)
    hand_thread.daemon = True # Allows the thread to exit when the main program exits
    hand_thread.start()

    # Give hand detection thread a moment to start (especially camera initialization)
    pygame.time.wait(500)

    # Run the Pygame game in the main thread
    run_game()

    # The threads should terminate gracefully due to game_active flag
    print("Program finished.")