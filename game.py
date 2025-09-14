import random
import pgzrun

TILE_SIZE = 32
ROWS = 15
COLS = 24
WIDTH = COLS * TILE_SIZE
HEIGHT = ROWS * TILE_SIZE
TITLE = "Crystal Hunt"

HERO_X_SPEED = 5
HERO_Y_SPEED = 5
MISSILE_SPEED = 5
ARROW_SPEED = 10
RANGER_Y_SPEED = 2.2

HERO_ATTACK_COOLDOWN = 0.8
RANGER_SHOT_MIN_INTERVAL = 1.2
RANGER_SHOT_MAX_INTERVAL = 3.2

N_MISSILE_FRAMES = 4

HERO_IDLE_ANIMATION_SPEED = 0.1
HERO_WALK_ANIMATION_SPEED = 0.1
RANGER_ANIMATION_SPEED = 0.15
CRYSTAL_ANIMATION_SPEED = 0.1
MISSILE_ANIMATION_SPEED = 0.2

CRYSTAL_INITIAL_POSITION = (WIDTH // 2 - TILE_SIZE, HEIGHT // 2 - TILE_SIZE)
SOLID_TILE_IDS = {1, 6, 32, 10, 2, 3, 18, 24, 17}
MUSIC_VOLUME = 0.1
MUSIC_TRACK = "medieval"

game_state = "menu"
elapsed_time = 0.0
music_muted = False
sound_muted = False
crystal_collected = False
m_key_pressed = False
_music_started_once = False

def build_map(filename, tile_size):
    with open(filename, "r", encoding="utf-8") as f:
        contents = f.read().splitlines()
    contents = [c.split(",") for c in contents]

    for row_idx in range(len(contents)):
        for col_idx in range(len(contents[0])):
            val = contents[row_idx][col_idx].strip()
            if val.isdigit() or (val.startswith("-") and val[1:].isdigit()):
                contents[row_idx][col_idx] = int(val)

    items = []
    collisions = []
    for row_idx in range(len(contents)):
        for col_idx in range(len(contents[0])):
            tile_num = contents[row_idx][col_idx]
            if tile_num != -1:
                # Ajuste do caminho do tileset para corresponder à pasta images/tiles/
                item = Actor(f"tileset/tile_{tile_num}")
                item.topleft = (tile_size * col_idx, tile_size * row_idx)
                items.append(item)
                if tile_num in SOLID_TILE_IDS:
                    collisions.append(item)
    return items, collisions

def create_sprite_animation_frames(actor_name, animation_suffix, n_frames, start_index=0):
    frames = []
    for i in range(n_frames):
        idx = i + start_index
        if animation_suffix:
            frames.append(f"{actor_name}_{animation_suffix}_{idx}")
        else:
            frames.append(f"{actor_name}_{idx}")
    return frames

HERO_IDLE_FRAMES = create_sprite_animation_frames("hero", "", 10, 50)
HERO_IDLE_LEFT_FRAMES = create_sprite_animation_frames("hero", "esquerda", 10, 50)
HERO_WALK_FRAMES = create_sprite_animation_frames("hero", "", 10, 70)
HERO_WALK_LEFT_FRAMES = create_sprite_animation_frames("hero", "esquerda", 10, 70)
HERO_ATTACK_FRAMES = create_sprite_animation_frames("hero", "", 10, 80)
HERO_ATTACK_LEFT_FRAMES = create_sprite_animation_frames("hero", "esquerda", 10, 80)

RANGER_IDLE_FRAMES = create_sprite_animation_frames("ranger", "", 10, 50)
RANGER_WALK_FRAMES = create_sprite_animation_frames("ranger", "", 10, 70)
RANGER_ATTACK_FRAMES = create_sprite_animation_frames("ranger", "", 10, 80)
RANGER_DEATH_FRAMES = create_sprite_animation_frames("ranger", "", 10, 90)

CRYSTAL_FRAMES = create_sprite_animation_frames("blue_crystal", "", 4, 0)

MISSILE_FRAMES = create_sprite_animation_frames("missile", "", N_MISSILE_FRAMES, 0)
ARROW_FRAMES = create_sprite_animation_frames("arrow", "", 1, 0)

game_map, walls = build_map("mapa.csv", TILE_SIZE)

class Projectile:
    def __init__(self, frames, x, y, vx, team):
        self.actor = Actor(frames[0])
        self.frames = frames
        self.actor.center = (x, y)
        self.vx = vx
        self.anim = 0.0
        self.team = team  # "hero" ou "enemy"

    def update(self):
        self.actor.x += self.vx
        if len(self.frames) > 1:
            self.anim += MISSILE_ANIMATION_SPEED
            self.actor.image = self.frames[int(self.anim) % len(self.frames)]

    def draw(self):
        self.actor.draw()

    def out_of_bounds(self):
        return (
            self.actor.right < 0 or self.actor.left > WIDTH or self.actor.bottom < 0 or self.actor.top > HEIGHT
        )


class Ranger:
    def __init__(self, x, y):
        self.actor = Actor(RANGER_IDLE_FRAMES[0])
        self.actor.pos = (x, y)
        self.state = "walk"
        self.anim_index = 0
        self.vy = RANGER_Y_SPEED if random.random() < 0.5 else -RANGER_Y_SPEED
        self.next_shot_at = elapsed_time + random.uniform(
            RANGER_SHOT_MIN_INTERVAL, RANGER_SHOT_MAX_INTERVAL
        )
        self.has_fired_in_attack = False
        self.idle_until = 0.0
        self._saved_vy = self.vy

    def update_ai(self):
        if self.state in ("dying", "attack"):
            return
        if self.state == "idle":
            if elapsed_time >= self.idle_until:
                self.state = "walk"
                self.vy = self._saved_vy if self._saved_vy != 0 else (
                    RANGER_Y_SPEED if random.random() < 0.5 else -RANGER_Y_SPEED
                )
            return
        old_y = self.actor.y
        delta_y = self.vy
        move_and_collide(self.actor, 0, delta_y, walls)
        hit_boundary = (self.actor.top <= 0) or (self.actor.bottom >= HEIGHT)
        stopped = abs(self.actor.y - old_y) < 0.1 and delta_y != 0
        if hit_boundary or stopped:
            self.vy = -self.vy
        if elapsed_time >= self.next_shot_at:
            self.state = "attack"
            self.anim_index = 0
            self.has_fired_in_attack = False
            return
        if random.random() < 0.003:
            self._saved_vy = self.vy
            self.vy = 0
            self.state = "idle"
            self.anim_index = 0
            self.idle_until = elapsed_time + random.uniform(0.6, 1.2)

    def animate(self):
        if self.state == "dying":
            if self.anim_index < len(RANGER_DEATH_FRAMES) - 1:
                self.anim_index += 1
                self.actor.image = RANGER_DEATH_FRAMES[int(self.anim_index)]
            else:
                return "remove"
            return None
        if self.state == "attack":
            self.anim_index += 1
            frame_idx = int(self.anim_index) % len(RANGER_ATTACK_FRAMES)
            self.actor.image = RANGER_ATTACK_FRAMES[frame_idx]
            halfway = len(RANGER_ATTACK_FRAMES) // 2
            if not self.has_fired_in_attack and self.anim_index >= halfway:
                launch_ranger_arrow(self)
                self.has_fired_in_attack = True
            if self.anim_index >= len(RANGER_ATTACK_FRAMES) - 1:
                self.state = "walk"
                self.anim_index = 0
                self.has_fired_in_attack = False
                self.next_shot_at = elapsed_time + random.uniform(
                    RANGER_SHOT_MIN_INTERVAL, RANGER_SHOT_MAX_INTERVAL
                )
            return None
        frames = RANGER_WALK_FRAMES if self.state == "walk" else RANGER_IDLE_FRAMES
        self.anim_index = (self.anim_index + 1) % len(frames)
        self.actor.image = frames[int(self.anim_index)]
        return None

    def draw(self):
        self.actor.draw()


class Hero:
    def __init__(self, x, y):
        self.actor = Actor(HERO_IDLE_FRAMES[0])
        self.actor.pos = (x, y)
        self.vx = 0
        self.vy = 0
        self.state = "idle"
        self.direction = "right"
        self.anim_index = 0
        self.attack_active = False
        self.last_attack_time = 0.0
        self.health = 3

    def update(self):
        if self.attack_active:
            self.vx = 0
            self.vy = 0
        else:
            delta_x = (1 if keyboard.right else 0) - (1 if keyboard.left else 0)
            delta_y = (1 if keyboard.down else 0) - (1 if keyboard.up else 0)
            self.vx = delta_x * HERO_X_SPEED
            self.vy = delta_y * HERO_Y_SPEED
        if self.vx > 0:
            self.direction = "right"
        elif self.vx < 0:
            self.direction = "left"
        move_and_collide(self.actor, self.vx, self.vy, walls)

    def try_attack(self):
        global elapsed_time
        if elapsed_time - self.last_attack_time < HERO_ATTACK_COOLDOWN:
            return None
        self.attack_active = True
        self.state = "attack"
        self.anim_index = 0
        self.last_attack_time = elapsed_time
        sounds.lightning.play()
        if self.direction == "right":
            x, y = self.actor.midright
            return Projectile(MISSILE_FRAMES, x, y, MISSILE_SPEED, "hero")
        else:
            x, y = self.actor.midleft
            return Projectile(MISSILE_FRAMES, x, y, -MISSILE_SPEED, "hero")

    def animate(self):
        if self.state == "attack" and self.attack_active:
            frames = HERO_ATTACK_FRAMES if self.direction == "right" else HERO_ATTACK_LEFT_FRAMES
            if self.anim_index < len(frames) - 1:
                self.anim_index += 1
                self.actor.image = frames[int(self.anim_index)]
            else:
                self.attack_active = False
                self.anim_index = 0
                moving = self.vx != 0 or self.vy != 0
                self.state = "walk" if moving else "idle"
                self.actor.image = (HERO_WALK_FRAMES if moving else HERO_IDLE_FRAMES)[int(self.anim_index)]
        else:
            if self.vx != 0 or self.vy != 0:
                self.state = "walk"
                frames = HERO_WALK_FRAMES if self.direction == "right" else HERO_WALK_LEFT_FRAMES
            else:
                self.state = "idle"
                frames = HERO_IDLE_FRAMES if self.direction == "right" else HERO_IDLE_LEFT_FRAMES
            self.anim_index = (self.anim_index + 1) % len(frames)
            self.actor.image = frames[int(self.anim_index)]

    def draw(self):
        self.actor.draw()

hero = Hero(TILE_SIZE * 2, HEIGHT // 2 + TILE_SIZE)
crystal = Actor(CRYSTAL_FRAMES[0])
crystal.topleft = CRYSTAL_INITIAL_POSITION
crystal.frame_index = 0

rangers = []
projectiles = []
hearts = []


for x in (40, 80, 120):
    heart = Actor("heart"); heart.pos = (x, 50); hearts.append(heart)

for i in range(1, 6):
    rangers.append(Ranger(WIDTH - TILE_SIZE, HEIGHT / 6 * i))

def launch_hero_missile():
        m = hero.try_attack()
        if m is not None:
            projectiles.append(m)

def launch_ranger_arrow(ranger_obj):
    projectiles.append(Projectile(ARROW_FRAMES, *ranger_obj.actor.center, -ARROW_SPEED, "enemy"))

def update_projectiles():
    to_remove = []
    for p in projectiles:
        p.update()
        if p.out_of_bounds():
            to_remove.append(p)
            continue
        if any(p.actor.colliderect(w) for w in walls):
            to_remove.append(p)
            continue
        if p.team == "hero":
            for r in rangers:
                if r.state != "dying" and p.actor.colliderect(r.actor):
                    to_remove.append(p)
                    r.state = "dying"; r.anim_index = 0; r.has_fired_in_attack = False
                    break
        else:
            if p.actor.colliderect(hero.actor):
                hero.health -= 1
                if hero.health <= 0:
                    print("Hero died! Game over.")
                    exit()
                to_remove.append(p)
    for p in to_remove:
        if p in projectiles:
            projectiles.remove(p)

def update_rangers_ai():
    for r in rangers:
        r.update_ai()

def update(dt):
    global elapsed_time, game_state, music_muted, crystal_collected, m_key_pressed
    elapsed_time += dt
    if game_state == "menu":
        if keyboard.a:
            game_state = "game"
            start_background_music()
        if keyboard.escape:
            game_state = "quit"
        if keyboard.m and not m_key_pressed:
            m_key_pressed = True
            toggle_music_mute()
        if not keyboard.m:
            m_key_pressed = False
        return
    if game_state == "quit":
        exit()
    if game_state == "game":
        if (keyboard.space and not hero.attack_active
            and (elapsed_time - hero.last_attack_time 
                 >= HERO_ATTACK_COOLDOWN)):
            launch_hero_missile()
        hero.update()
        update_projectiles()
        update_rangers_ai()
        if not rangers and not crystal_collected:
            if hero.actor.colliderect(crystal):
                crystal_collected = True
                print("You collected the crystal! Victory!")
                game_state = "menu"
                reset_game()

def reset_game():
    global crystal_collected, rangers, projectiles, hero, elapsed_time
    crystal_collected = False
    rangers.clear()
    projectiles.clear()
    hero = Hero(TILE_SIZE * 2, HEIGHT // 2 + TILE_SIZE)
    elapsed_time = 0.0
    for i in range(1, 6):
        rangers.append(Ranger(WIDTH - TILE_SIZE, HEIGHT / 6 * i))

def move_and_collide(actor, delta_x, delta_y, obstacles):
    if delta_x != 0:
        actor.x += delta_x
        for obj in obstacles:
            if actor.colliderect(obj):
                if delta_x > 0:
                    actor.right = obj.left
                else:
                    actor.left = obj.right
    if delta_y != 0:
        actor.y += delta_y
        for obj in obstacles:
            if actor.colliderect(obj):
                if delta_y > 0:
                    actor.bottom = obj.top
                else:
                    actor.top = obj.bottom
    if actor.left < 0:
        actor.left = 0
    if actor.right > WIDTH:
        actor.right = WIDTH
    if actor.top < 0:
        actor.top = 0
    if actor.bottom > HEIGHT:
        actor.bottom = HEIGHT

def animate_hero():
    hero.animate()

def animate_crystal():
    global crystal
    crystal.frame_index = (crystal.frame_index + 1) % len(CRYSTAL_FRAMES)
    crystal.image = CRYSTAL_FRAMES[int(crystal.frame_index)]

def animate_rangers():
    global rangers
    to_remove = []
    for r in rangers:
        res = r.animate()
        if res == "remove":
            to_remove.append(r)
    for r in to_remove:
        if r in rangers:
            rangers.remove(r)

clock.schedule_interval(animate_hero, HERO_IDLE_ANIMATION_SPEED)
clock.schedule_interval(animate_crystal, CRYSTAL_ANIMATION_SPEED)
clock.schedule_interval(animate_rangers, RANGER_ANIMATION_SPEED)

def start_background_music():
    global _music_started_once
    if not music_muted and not _music_started_once:
        music.set_volume(MUSIC_VOLUME)
        music.play(MUSIC_TRACK)
        _music_started_once = True

def toggle_music_mute():
    # Alterna apenas a música (como era antes)
    global music_muted, _music_started_once
    music_muted = not music_muted
    if music_muted:
        music.pause()
    else:
        if _music_started_once:
            music.unpause()
        else:
            start_background_music()

def draw():
    screen.clear()
    screen.fill("skyblue")
    for tile in game_map:
        tile.draw()
    if game_state == "menu":
        screen.draw.text(
            "CRYSTAL HUNT",
            center=(WIDTH // 2, HEIGHT // 2 - 80),
            fontsize=60,
            color="white",
        )
        screen.draw.text(
            "Pressione A para jogar",
            center=(WIDTH // 2, HEIGHT // 2),
            fontsize=35,
            color="yellow",
        )
        screen.draw.text(
            "Pressione ESC para sair",
            center=(WIDTH // 2, HEIGHT // 2 + 50),
            fontsize=30,
            color="red",
        )
        mute_status_text = "Mutada" if music_muted else "Tocando"
        screen.draw.text(
            f"Pressione M para alternar a música ({mute_status_text})",
            center=(WIDTH // 2, HEIGHT // 2 + 100),
            fontsize=30,
            color="green",
        )
        return
    hero.draw()
    for r in rangers:
        r.draw()
    if not rangers and not crystal_collected:
        crystal.draw()
    for p in projectiles:
        p.draw()
    for heart_icon in hearts[:hero.health]:
        heart_icon.draw()

start_background_music()
pgzrun.go()