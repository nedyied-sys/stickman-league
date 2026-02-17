import pygame
import math
import random
import sys
import struct
import wave
import os
import time

# ==========================================
# === 1. АУДИО ДВИЖОК (ГЕНЕРАЦИЯ ЗВУКОВ) ===
# ==========================================
print("SYSTEM STARTUP...")

def generate_wave(freq_start, freq_end, duration, vol=0.5, type='sin'):
    sample_rate = 44100
    n_samples = int(sample_rate * duration)
    data = bytearray()
    for i in range(n_samples):
        t = i / n_samples
        freq = freq_start + (freq_end - freq_start) * (t**1.2)
        phase = 2 * math.pi * freq * (i / sample_rate)
        val = 0.0
        if type == 'sin':
            val = math.sin(phase)
        elif type == 'sqr':
            val = 0.5 if math.sin(phase) > 0 else -0.5
        elif type == 'saw':
            val = 2 * (phase/(2*math.pi) - math.floor(0.5 + phase/(2*math.pi))) - 1
        elif type == 'tri':
            val = abs((phase / math.pi) % 2 - 1) * 2 - 1
        # envelope
        env = 1.0
        if t < 0.1:
            env = t / 0.1
        if t > 0.8:
            env = 1.0 - (t - 0.8) / 0.2
        val = val * vol * env
        # clip to [-1, 1]
        if val > 1.0:
            val = 1.0
        elif val < -1.0:
            val = -1.0
        data.extend(struct.pack('<h', int(32000 * val)))
    return data

def save_wav(name, data):
    with wave.open(name, 'w') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(44100)
        f.writeframes(data)

# Список всех необходимых звуков
sound_files = {
    "s_pistol.wav": generate_wave(600, 200, 0.1, 0.4, 'sqr'),
    "s_shotgun.wav": generate_wave(150, 40, 0.3, 0.5, 'saw'),
    "s_ak47.wav": generate_wave(400, 200, 0.08, 0.3, 'sqr'),
    "s_minigun.wav": generate_wave(500, 300, 0.06, 0.25, 'saw'),
    "s_jump.wav": generate_wave(200, 400, 0.2, 0.3, 'sin'),
    "s_hit.wav": generate_wave(150, 50, 0.1, 0.5, 'tri'),
    "s_coin.wav": generate_wave(1000, 1500, 0.2, 0.3, 'sin'),
    "s_dash.wav": generate_wave(300, 600, 0.2, 0.2, 'tri'),
    "s_click.wav": generate_wave(800, 800, 0.05, 0.2, 'sin'),
    "s_boom.wav": generate_wave(100, 10, 0.4, 0.6, 'saw'),
    "s_heartbreak.wav": generate_wave(200, 50, 0.5, 0.7, 'saw')
}

# Генерируем недостающие звуки
for fname, data in sound_files.items():
    if not os.path.exists(fname):
        save_wav(fname, data)
        print(f"Generated {fname}")

# Фолбэк-бит
if not os.path.exists("fallback_beat.wav"):
    beat = bytearray()
    for i in range(44100 * 2):
        val = math.sin(i*0.01) * 0.2 if i % 10000 < 500 else 0
        if val > 1.0: val = 1.0
        elif val < -1.0: val = -1.0
        beat.extend(struct.pack('<h', int(32000*val)))
    save_wav("fallback_beat.wav", beat)

# ==========================================
# === 2. КОНФИГУРАЦИЯ ===
# ==========================================
WIDTH, HEIGHT = 1000, 600
FPS = 60
GRAVITY = 0.6
FLOOR_Y = 520

# Цвета (сохраняем оригинальные, но добавляем новые для террористов)
WHITE = (220, 220, 255)
BLACK = (8, 8, 12)
RED = (255, 50, 50)
DARK_RED = (150, 0, 0)
NEON_RED = (255, 0, 80)
GOLD = (255, 200, 50)
ORANGE = (255, 140, 0)
YELLOW = (255, 255, 120)
BLUE = (0, 200, 255)           # цвет игрока (оставляем)
NEON_GREEN = (50, 255, 50)
PURPLE = (180, 50, 255)
GRAY = (80, 80, 80)
LIGHT_GRAY = (150, 150, 150)
BROWN = (101, 67, 33)
GRID_COLOR = (40, 0, 60)
SKY_TOP = (10, 10, 30)
SKY_BOT = (30, 10, 40)
HEART_COLOR = (255, 80, 120)

pygame.init()
pygame.mixer.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Stickman's League: Police vs Terrorists")
clock = pygame.time.Clock()

# Шрифты
font_name = pygame.font.match_font('consolas')
if not font_name:
    font_name = pygame.font.match_font('arial')
font_ui = pygame.font.Font(font_name, 16)
font_big = pygame.font.Font(font_name, 60)
font_tut = pygame.font.Font(font_name, 22)
font_small = pygame.font.Font(font_name, 14)

# Загрузка звуков
sounds = {}
for key in ["pistol", "shotgun", "ak47", "minigun", "jump", "hit", "coin", "dash", "click", "boom", "heartbreak"]:
    try:
        sounds[key] = pygame.mixer.Sound(f"s_{key}.wav")
        sounds[key].set_volume(0.3)
    except Exception as e:
        print(f"Warning: Could not load sound s_{key}.wav: {e}")

# ==========================================
# === 3. МУЗЫКАЛЬНЫЙ ПЛЕЕР (ОРИГИНАЛЬНЫЙ) ===
# ==========================================
class VinylPlayer:
    def __init__(self):
        self.tracks = [
            ("Cable Kids - Come To Play", "cable_kids_come-to-play.mp3"),
            ("{DJ-n} - Thermodynamix", "dj-n_thermodynamix.mp3"),
            ("Shadow Fight 2 - Burning Town", "burning_town.mp3")
        ]
        self.current_idx = -1
        self.state = "HIDDEN"  # HIDDEN, IN, SPIN, OUT
        self.pos_x = -150
        self.angle = 0
        self.timer = 0
        self.current_text = ""
        self.fallback = "fallback_beat.wav"
        # Создаём поверхность диска
        self.disk_surf = pygame.Surface((100, 100), pygame.SRCALPHA)
        pygame.draw.circle(self.disk_surf, (20, 20, 20), (50, 50), 50)
        for i in range(10, 45, 5):
            pygame.draw.circle(self.disk_surf, (40, 40, 40), (50, 50), i, 1)
        pygame.draw.circle(self.disk_surf, NEON_RED, (50, 50), 20)

    def play_next(self):
        self.current_idx = (self.current_idx + 1) % len(self.tracks)
        name, filename = self.tracks[self.current_idx]
        self.current_text = name
        try:
            pygame.mixer.music.load(filename)
            pygame.mixer.music.set_volume(0.4)
            pygame.mixer.music.play()
            self.show()
        except Exception:
            if self.current_idx == 0:
                try:
                    pygame.mixer.music.load(self.fallback)
                    pygame.mixer.music.play(-1)
                    self.current_text = "AUTO-GENERATED: CYBER BEAT"
                    self.show()
                except:
                    pass
            else:
                self.play_next()

    def show(self):
        self.state = "IN"
        self.pos_x = -150
        self.timer = 300

    def update(self):
        if not pygame.mixer.music.get_busy():
            self.play_next()
        self.angle = (self.angle - 3) % 360
        if self.state == "IN":
            self.pos_x += 5
            if self.pos_x >= 60:
                self.state = "SPIN"
        elif self.state == "SPIN":
            self.timer -= 1
            if self.timer <= 0:
                self.state = "OUT"
        elif self.state == "OUT":
            self.pos_x -= 5
            if self.pos_x <= -150:
                self.state = "HIDDEN"

    def draw(self, sc):
        if self.state == "HIDDEN":
            return
        final_disk = self.disk_surf.copy()
        if self.pos_x > 0:
            bg = pygame.Rect(0, 70, self.pos_x + 200, 30)
            pygame.draw.rect(sc, (0, 0, 0, 180), bg)
            lbl = font_ui.render(f"PLAYING: {self.current_text}", True, WHITE)
            sc.blit(lbl, (60, 75))
        rot = pygame.transform.rotate(final_disk, self.angle)
        rect = rot.get_rect(center=(self.pos_x, 85))
        sc.blit(rot, rect)

# ==========================================
# === 4. ГРАФИКА И ЭФФЕКТЫ ===
# ==========================================
def draw_background(sc, cam_x, offset_y=0):
    """Рисует реалистичный городской фон"""
    # градиент неба
    for y in range(HEIGHT):
        c = [SKY_TOP[i] + (SKY_BOT[i] - SKY_TOP[i]) * y / HEIGHT for i in range(3)]
        pygame.draw.line(sc, c, (0, y), (WIDTH, y))
    offset_x = cam_x % 50
    floor = FLOOR_Y + offset_y
    # тёмная земля (асфальт)
    pygame.draw.rect(sc, (20, 20, 25), (0, floor, WIDTH, HEIGHT - floor + 100))
    # линии дороги
    for i in range(0, WIDTH + 50, 50):
        x_pos = i - offset_x
        bx = x_pos - (x_pos - WIDTH / 2) * 0.3
        pygame.draw.line(sc, GRID_COLOR, (x_pos, floor), (bx, HEIGHT), 2)
    # линия горизонта
    pygame.draw.line(sc, (100, 100, 120), (0, floor), (WIDTH, floor), 3)
    # разметка на дороге
    for i in range(0, WIDTH, 100):
        x_pos = i - offset_x % 100
        pygame.draw.rect(sc, (150, 150, 150), (x_pos, floor-5, 40, 5))

def draw_madness_char(sc, x, y, color, facing, angle, weapon, walk_anim, alive, scale=1.0, is_terrorist=False):
    """Рисует персонажа: полицейский (оригинальный стикмен) или террорист (изменённый)"""
    body_y = y - 45 * scale
    body_h = 35 * scale
    if not alive:
        pygame.draw.line(sc, color, (x-20, y), (x+20, y), 5)
        return

    if is_terrorist:
        # Террорист - изменённый спрайт
        # Ноги
        walk = math.sin(walk_anim) * 10 * scale
        foot_1 = (x + walk, y)
        foot_2 = (x - walk, y)
        pygame.draw.circle(sc, (40, 40, 40), (int(foot_1[0]), int(foot_1[1])), int(8*scale))
        pygame.draw.circle(sc, (40, 40, 40), (int(foot_2[0]), int(foot_2[1])), int(8*scale))

        # Тело (чёрная куртка)
        body_color = (30, 30, 30)
        accent_color = DARK_RED
        rect = pygame.Rect(x - 12*scale, body_y, 24*scale, body_h)
        pygame.draw.rect(sc, body_color, rect, border_radius=5)
        pygame.draw.rect(sc, accent_color, (x - 6*scale, body_y + 5, 12*scale, 20*scale))

        # Голова
        head_y = body_y - 15 * scale
        head_color = (200, 160, 120)
        pygame.draw.circle(sc, head_color, (int(x), int(head_y)), int(14*scale))
        # Красные глаза
        eye_x = x + (5*scale if facing == 1 else -5*scale)
        pygame.draw.circle(sc, RED, (int(eye_x), int(head_y-3)), int(3*scale))
        # Маска
        pygame.draw.rect(sc, BLACK, (int(x-8*scale), int(head_y-2), 16*scale, 6*scale))

        # Рука с оружием
        hand_dist = 25 * scale
        hand_x = x + math.cos(angle) * hand_dist
        hand_y = (body_y + 10) + math.sin(angle) * hand_dist
        pygame.draw.circle(sc, head_color, (int(hand_x), int(hand_y)), int(7*scale))

        # Оружие
        end_x = hand_x + math.cos(angle) * 30 * scale
        end_y = hand_y + math.sin(angle) * 30 * scale
        if weapon == 0:
            pygame.draw.line(sc, (100, 100, 100), (hand_x, hand_y), (end_x, end_y), int(5*scale))
        elif weapon == 1:
            pygame.draw.line(sc, (80, 80, 80), (hand_x, hand_y), (end_x, end_y), int(4*scale))
        elif weapon == 2:
            pygame.draw.line(sc, (139, 69, 19), (hand_x, hand_y), (end_x, end_y), int(8*scale))
        elif weapon == 3:
            pygame.draw.line(sc, (50, 50, 50), (hand_x, hand_y), (end_x, end_y), int(6*scale))
        elif weapon == 4:
            pygame.draw.line(sc, (30, 30, 30), (hand_x, hand_y), (end_x, end_y), int(10*scale))
    else:
        # Оригинальный стикмен (полицейский) - без изменений
        walk = math.sin(walk_anim) * 10 * scale
        foot_1 = (x + walk, y)
        foot_2 = (x - walk, y)
        pygame.draw.circle(sc, (20, 20, 20), (int(foot_1[0]), int(foot_1[1])), int(8*scale))
        pygame.draw.circle(sc, (20, 20, 20), (int(foot_2[0]), int(foot_2[1])), int(8*scale))

        rect = pygame.Rect(x - 12*scale, body_y, 24*scale, body_h)
        pygame.draw.rect(sc, (40, 40, 45), rect, border_radius=5)
        pygame.draw.rect(sc, color, (x - 6*scale, body_y + 5, 12*scale, 20*scale))

        head_y = body_y - 15 * scale
        pygame.draw.circle(sc, (30, 30, 30), (int(x), int(head_y)), int(14*scale))
        eye_x = x + (5*scale if facing == 1 else -5*scale)
        pygame.draw.line(sc, color, (eye_x-3, head_y), (eye_x+3, head_y), 3)

        hand_dist = 25 * scale
        hand_x = x + math.cos(angle) * hand_dist
        hand_y = (body_y + 10) + math.sin(angle) * hand_dist
        pygame.draw.circle(sc, (30, 30, 30), (int(hand_x), int(hand_y)), int(7*scale))

        end_x = hand_x + math.cos(angle) * 30 * scale
        end_y = hand_y + math.sin(angle) * 30 * scale
        w_col = (20, 20, 20)
        w_thick = 6
        if weapon == 2:
            w_col = (100, 50, 0)
            w_thick = 8
        if weapon == 4:
            w_col = (50, 50, 60)
            w_thick = 10
        pygame.draw.line(sc, w_col, (hand_x, hand_y), (end_x, end_y), int(w_thick*scale))

def draw_heart(sc, x, y, size, broken=False):
    if broken:
        pygame.draw.polygon(sc, HEART_COLOR, [(x - size//2, y - size//2),
                                              (x, y),
                                              (x + size//2, y - size//2)], 0)
        pygame.draw.polygon(sc, HEART_COLOR, [(x - size//2, y + size//2),
                                              (x, y),
                                              (x + size//2, y + size//2)], 0)
    else:
        points = []
        for i in range(10):
            t = i * 0.628
            xp = x + size * 16 * math.sin(t)**3
            yp = y - size * (13 * math.cos(t) - 5 * math.cos(2*t) - 2 * math.cos(3*t) - math.cos(4*t))
            points.append((xp, yp))
        pygame.draw.polygon(sc, HEART_COLOR, points)

# ==========================================
# === 5. ИГРОВЫЕ КЛАССЫ ===
# ==========================================
class Particle:
    def __init__(self, x, y, color, size, life, mode='phys', text=''):
        self.x, self.y = x, y
        self.color = color
        self.size = size
        self.life = life
        self.max_life = life
        self.mode = mode
        self.text = text
        self.vx = random.uniform(-4, 4)
        self.vy = random.uniform(-4, 4)
        if mode == 'text':
            self.vy = -2

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.mode == 'phys':
            self.vy += 0.5
            if self.y > FLOOR_Y:
                self.y = FLOOR_Y
                self.vy *= -0.6
                self.vx *= 0.8
        self.life -= 1

    def draw(self, sc, cx):
        if self.life <= 0:
            return
        alpha = int(255 * (self.life / self.max_life))
        if self.mode == 'text':
            txt = font_ui.render(self.text, True, self.color)
            sc.blit(txt, (self.x - cx, self.y))
        else:
            s = pygame.Surface((int(self.size*2), int(self.size*2)), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, alpha), (int(self.size), int(self.size)), int(self.size))
            sc.blit(s, (self.x - cx - self.size, self.y - self.size))

class Bullet:
    def __init__(self, x, y, angle, speed, dmg, owner):
        self.x, self.y = x, y
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed
        self.dmg = dmg
        self.owner = owner  # 'p' - полиция, 'e' - террористы
        self.alive = True

    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.y > FLOOR_Y + 20:
            self.alive = False

    def draw(self, sc, cx):
        c = BLUE if self.owner == 'p' else RED
        pygame.draw.line(sc, c, (self.x - cx, self.y), (self.x - self.vx - cx, self.y - self.vy), 4)
        pygame.draw.line(sc, WHITE, (self.x - cx, self.y), (self.x - self.vx - cx, self.y - self.vy), 1)

class Stickman:
    def __init__(self, x, y, color, is_player=False, ai='melee', is_vegetable=False):
        self.x, self.y = x, y
        self.color = color
        self.is_player = is_player
        self.ai = ai
        self.is_vegetable = is_vegetable
        if ai == 'boss':
            self.max_hp = 500
            self.speed = 3
            self.weapon = 4
        elif ai == 'tank':
            self.max_hp = 150
            self.speed = 2
            self.weapon = 4
        elif ai == 'shooter':
            self.max_hp = 40
            self.speed = 4.5
            self.weapon = 1
        else:  # melee
            self.max_hp = 40
            self.speed = 3.5
            self.weapon = 0

        if is_vegetable:
            self.max_hp = 20
            self.speed = 0
            self.weapon = 0

        self.hp = self.max_hp
        if is_player:
            self.speed = 7
            self.weapon = 1
        self.ammo = {1: 999, 2: 40, 3: 150, 4: 600}
        self.mag = {1: 12, 2: 8, 3: 30, 4: 100}
        self.cur_mag = self.mag.copy()
        self.vx, self.vy = 0, 0
        self.alive = True
        self.invincible = 0
        self.dash_cd = 0
        self.reload_t = 0
        self.shoot_cd = 0
        self.walk_anim = 0
        self.facing = 1
        self.dmg_mult = 1.0
        self.god_mode = False

    def apply_upgrades(self, upgrades):
        if self.is_player:
            self.max_hp = 100 + upgrades.get('hp', 0) * 20
            self.hp = self.max_hp
            self.speed = 7 + upgrades.get('spd', 0)
            self.dmg_mult = 1.0 + (upgrades.get('dmg', 0) * 0.2)

    def update(self):
        if not self.alive or self.is_vegetable:
            return
        self.vy += GRAVITY
        if not self.is_vegetable:
            self.x += self.vx
        self.y += self.vy
        if self.y >= FLOOR_Y:
            self.y = FLOOR_Y
            self.vy = 0
        if abs(self.vx) > 0.1:
            self.walk_anim += 0.3
        if self.shoot_cd > 0:
            self.shoot_cd -= 1
        if self.invincible > 0:
            self.invincible -= 1
        if self.dash_cd > 0:
            self.dash_cd -= 1
        if self.reload_t > 0:
            self.reload_t -= 1
            if self.reload_t == 0:
                self.cur_mag[self.weapon] = self.mag[self.weapon]

    def draw(self, sc, cx):
        angle = 0
        if self.is_player:
            mx, my = pygame.mouse.get_pos()
            angle = math.atan2(my - (self.y - 50), mx - (self.x - cx))
            self.facing = 1 if mx > (self.x - cx) else -1
        else:
            angle = 0 if self.facing == 1 else math.pi

        scale = 1.5 if self.ai in ['tank', 'boss'] else 1.0
        is_terrorist = not self.is_player
        draw_madness_char(sc, self.x - cx, self.y, self.color, self.facing,
                         angle, self.weapon, self.walk_anim, self.alive, scale, is_terrorist)

        if self.reload_t > 0 and self.alive:
            pygame.draw.rect(sc, YELLOW, (self.x - cx - 20, self.y - 110,
                                          40 * (self.reload_t / 60), 4))

        if not self.is_player and self.hp < self.max_hp and self.alive:
            bar_width = 80 if self.ai == 'boss' else 50
            pygame.draw.rect(sc, BLACK, (self.x - cx - bar_width//2, self.y - 95, bar_width, 6))
            pygame.draw.rect(sc, RED, (self.x - cx - bar_width//2, self.y - 95,
                                       bar_width * (self.hp / self.max_hp), 6))

    def shoot(self, bullets, particles, shake, infinite_ammo=False):
        if self.shoot_cd > 0 or self.reload_t > 0:
            return
        if self.is_player and not infinite_ammo and self.cur_mag[self.weapon] <= 0:
            self.reload_t = 60
            return
        if self.is_player and not infinite_ammo:
            self.cur_mag[self.weapon] -= 1

        if self.is_player:
            mx, my = pygame.mouse.get_pos()
            angle = math.atan2(my - (self.y - 50), mx - (self.x - game.cam_x))
        else:
            angle = 0 if self.facing == 1 else math.pi

        sx = self.x + math.cos(angle) * 40
        sy = (self.y - 50) + math.sin(angle) * 40
        particles.append(Particle(sx, sy, YELLOW, 6, 4, 'phys'))

        dmg = 1.0 * (self.dmg_mult if self.is_player else 1.0)
        stats = {1: ['pistol', 0.02, 20, 15, 15, 2],
                 2: ['shotgun', 0.2, 18, 12, 45, 10],
                 3: ['ak47', 0.05, 22, 12, 7, 3],
                 4: ['minigun', 0.08, 25, 8, 3, 1]}
        w = stats.get(self.weapon, stats[1])
        if w[0] in sounds:
            sounds[w[0]].play()

        cnt = 6 if self.weapon == 2 else 1
        for _ in range(cnt):
            a = angle + random.uniform(-w[1], w[1])
            bullets.append(Bullet(sx, sy, a, w[2], w[3] * dmg,
                                   'p' if self.is_player else 'e'))
        self.shoot_cd = w[4]
        if self.is_player:
            shake[0] = w[5]

class Button:
    def __init__(self, x, y, w, h, text, action):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.action = action
        self.hover = False

    def draw(self, sc):
        c = NEON_GREEN if self.hover else BLUE
        pygame.draw.rect(sc, c, self.rect, 2)
        pygame.draw.rect(sc, (0, 0, 0, 150), self.rect)
        txt = font_tut.render(self.text, True, c)
        sc.blit(txt, (self.rect.centerx - txt.get_width() // 2,
                      self.rect.centery - txt.get_height() // 2))

    def update(self, events):
        mx, my = pygame.mouse.get_pos()
        self.hover = self.rect.collidepoint(mx, my)
        for e in events:
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.hover:
                if 'click' in sounds:
                    sounds['click'].play()
                return self.action
        return None

# ==========================================
# === 6. ГЛАВНЫЙ КЛАСС ИГРЫ ===
# ==========================================
class Game:
    def __init__(self):
        self.state = "MENU"
        self.souls = 0
        self.high_score = 0
        self.kills = 0
        self.upgrades = {'hp': 0, 'dmg': 0, 'spd': 0}
        self.costs = {'hp': 15, 'dmg': 20, 'spd': 15}
        cx = WIDTH // 2
        self.m_btns = [Button(cx - 120, 280, 240, 50, "PLAY STORY", "play"),
                       Button(cx - 120, 340, 240, 50, "SANDBOX MODE", "sandbox"),
                       Button(cx - 120, 400, 240, 50, "UPGRADES", "shop"),
                       Button(cx - 120, 460, 240, 50, "SPRITES INFO", "sprites")]
        self.s_btns = [Button(cx - 200, 200, 400, 50, "MAX HP (+20) - 15", "buy_hp"),
                       Button(cx - 200, 270, 400, 50, "DAMAGE (+20%) - 20", "buy_dmg"),
                       Button(cx - 100, 450, 200, 50, "BACK", "menu")]
        self.go_btn = Button(cx - 100, 500, 200, 50, "MAIN MENU", "menu")
        self.sprites_btn = Button(cx - 100, 500, 200, 50, "BACK", "menu")

        self.loading_progress = 0
        self.fade_alpha = 0
        self.cutscene_timer = 0
        self.cutscene_phase = 0
        self.cutscene_text = ""
        self.warn_language = False

        self.go_timer = 0
        self.go_phase = 0
        self.heart_particles = []
        self.go_text_alpha = 0

        self.last_spawn_time = 0
        self.spawn_cooldown = 0.5

        self.reset_game()

    def reset_game(self):
        self.player = Stickman(100, FLOOR_Y, BLUE, True)
        self.player.apply_upgrades(self.upgrades)
        self.enemies = []
        self.bullets = []
        self.particles = []
        self.wave = 0
        self.cam_x = 0
        self.shake = [0]
        self.sandbox_mode = False
        self.inf_ammo = False
        self.kills = 0
        self.cutscene_phase = 0

    def spawn_wave(self):
        if self.sandbox_mode:
            return
        self.wave += 1
        if self.wave > self.high_score:
            self.high_score = self.wave

        if self.wave == 5:
            self.state = "CUTSCENE_BOSS"
            self.cutscene_timer = 300
            self.cutscene_text = "Террористы вызвали подкрепление: Тяжёлый боевик!"
            return
        elif self.wave == 10:
            self.state = "CUTSCENE_BOSS"
            self.cutscene_timer = 300
            self.cutscene_text = "Лидер террористов вышел на поле боя! Уничтожь его!"
            return

        cnt = 3 + int(self.wave * 1.5)
        for _ in range(cnt):
            x = self.player.x + random.choice([-800, 800]) + random.randint(-100, 100)
            ai = 'melee'
            if self.wave > 2 and random.random() < 0.3:
                ai = 'shooter'
            if self.wave > 5 and random.random() < 0.15:
                ai = 'tank'
            if self.wave >= 10 and random.random() < 0.1:
                ai = 'boss'
            if ai == 'boss':
                c = PURPLE
            elif ai == 'tank':
                c = GRAY
            elif ai == 'shooter':
                c = ORANGE
            else:
                c = DARK_RED
            e = Stickman(x, FLOOR_Y, c, False, ai)
            self.enemies.append(e)

    def handle_input(self):
        keys = pygame.key.get_pressed()
        p = self.player

        left = keys[pygame.K_a] or keys[pygame.K_LEFT]
        right = keys[pygame.K_d] or keys[pygame.K_RIGHT]
        jump = keys[pygame.K_w] or keys[pygame.K_SPACE] or keys[pygame.K_UP]
        dash = keys[pygame.K_LSHIFT]
        reload = keys[pygame.K_r]

        if self.sandbox_mode:
            if keys[pygame.K_g]:
                p.god_mode = True
            if keys[pygame.K_i]:
                self.inf_ammo = True
            if keys[pygame.K_c]:
                self.enemies = []
            if pygame.mouse.get_pressed()[2]:
                current_time = time.time()
                if current_time - self.last_spawn_time > self.spawn_cooldown:
                    mx, my = pygame.mouse.get_pos()
                    self.enemies.append(Stickman(mx + self.cam_x, FLOOR_Y, DARK_RED, False, random.choice(['melee', 'shooter', 'tank'])))
                    self.last_spawn_time = current_time
            if keys[pygame.K_v]:
                current_time = time.time()
                if current_time - self.last_spawn_time > self.spawn_cooldown:
                    mx, my = pygame.mouse.get_pos()
                    self.enemies.append(Stickman(mx + self.cam_x, FLOOR_Y, BROWN, False, 'melee', is_vegetable=True))
                    self.last_spawn_time = current_time

        p.vx = (right - left) * p.speed
        if jump and p.y >= FLOOR_Y:
            p.vy = -14
            if 'jump' in sounds:
                sounds['jump'].play()
        if dash and p.dash_cd == 0 and p.vx != 0:
            p.dash_cd = 60
            p.vx *= 3
            p.invincible = 15
            if 'dash' in sounds:
                sounds['dash'].play()
            for _ in range(5):
                self.particles.append(Particle(p.x, p.y - 30, WHITE, 5, 20))

        if keys[pygame.K_1]:
            p.weapon = 1
        if keys[pygame.K_2]:
            p.weapon = 2
        if keys[pygame.K_3]:
            p.weapon = 3
        if keys[pygame.K_4]:
            p.weapon = 4
        if reload:
            p.reload_t = 60
        if pygame.mouse.get_pressed()[0]:
            p.shoot(self.bullets, self.particles, self.shake, self.inf_ammo)

    def update(self):
        events = pygame.event.get()
        for e in events:
            if e.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if e.type == pygame.KEYDOWN:
                if e.unicode in 'цфывЦФЫВ':
                    self.warn_language = True
                if e.key == pygame.K_SPACE and self.state == "TUTORIAL":
                    self.state = "FADE_OUT"
                if e.key == pygame.K_ESCAPE and self.state == "GAME_OVER":
                    self.state = "MENU"

        if self.state == "MENU":
            for b in self.m_btns:
                act = b.update(events)
                if act == "play":
                    self.reset_game()
                    self.state = "LOADING"
                if act == "sandbox":
                    self.reset_game()
                    self.state = "GAME"
                    self.sandbox_mode = True
                if act == "shop":
                    self.state = "SHOP"
                if act == "sprites":
                    self.state = "SPRITES"
            return

        if self.state == "SPRITES":
            act = self.sprites_btn.update(events)
            if act == "menu":
                self.state = "MENU"
            return

        if self.state == "FADE_OUT":
            self.fade_alpha += 5
            if self.fade_alpha >= 255:
                self.fade_alpha = 0
                self.state = "GAME"
                self.spawn_wave()
                music_player.play_next()
            return

        if self.state == "LOADING":
            self.loading_progress += 2
            if self.loading_progress >= 100:
                self.loading_progress = 0
                self.state = "CUTSCENE_INTRO"
                self.cutscene_timer = 400
            return

        if self.state == "CUTSCENE_INTRO":
            self.cutscene_timer -= 1
            if self.cutscene_timer <= 0:
                self.state = "TUTORIAL"
            return

        if self.state == "CUTSCENE_BOSS":
            self.cutscene_timer -= 1
            if self.cutscene_timer <= 0:
                self.state = "GAME"
                if self.wave == 5:
                    boss = Stickman(self.player.x + 600, FLOOR_Y, GRAY, False, 'tank')
                elif self.wave == 10:
                    boss = Stickman(self.player.x + 600, FLOOR_Y, PURPLE, False, 'boss')
                else:
                    boss = Stickman(self.player.x + 600, FLOOR_Y, GRAY, False, 'tank')
                self.enemies.append(boss)
            return

        if self.state == "SHOP":
            self.s_btns[0].text = f"HP +20 ({self.costs['hp']} Souls)"
            self.s_btns[1].text = f"DMG +20% ({self.costs['dmg']} Souls)"
            for b in self.s_btns:
                act = b.update(events)
                if act == "menu":
                    self.state = "MENU"
                if act == "buy_hp" and self.souls >= self.costs['hp']:
                    self.souls -= self.costs['hp']
                    self.upgrades['hp'] += 1
                    self.costs['hp'] += 10
                if act == "buy_dmg" and self.souls >= self.costs['dmg']:
                    self.souls -= self.costs['dmg']
                    self.upgrades['dmg'] += 1
                    self.costs['dmg'] += 20
            return

        if self.state == "TUTORIAL":
            return

        if self.state == "GAME":
            if self.player.hp <= 0 and self.player.alive:
                self.player.alive = False
                self.state = "GAME_OVER"
                self.go_timer = 0
                self.go_phase = 0
                self.heart_particles = []
                self.go_text_alpha = 0
                if 'heartbreak' in sounds:
                    sounds['heartbreak'].play()
                for _ in range(30):
                    self.heart_particles.append(Particle(WIDTH // 2, HEIGHT // 2 - 50,
                                                         HEART_COLOR, random.randint(2, 6), 60, 'phys'))

            music_player.update()
            if self.shake[0] > 0:
                self.shake[0] *= 0.9
            if self.player.alive:
                self.handle_input()
            self.player.update()

            target = self.player.x - WIDTH // 2 + self.player.vx * 20
            self.cam_x += (target - self.cam_x) * 0.1

            for b in self.bullets[:]:
                b.update()
                if b.owner == 'p':
                    for e in self.enemies:
                        if abs(b.x - e.x) < 30 and b.y > e.y - 80 and b.y < e.y:
                            e.hp -= b.dmg
                            b.alive = False
                            self.particles.append(Particle(e.x, e.y - 60, GOLD, 0, 40, 'text', text=str(int(b.dmg))))
                            for _ in range(3):
                                self.particles.append(Particle(e.x, e.y - 40, RED, 4, 30))
                            if e.hp <= 0:
                                self.enemies.remove(e)
                                self.souls += 5 if e.ai == 'boss' else 2
                                self.kills += 1
                                if 'boom' in sounds:
                                    sounds['boom'].play()
                                self.shake[0] += 5 if e.ai == 'boss' else 3
                            else:
                                if 'hit' in sounds:
                                    sounds['hit'].play()
                            break
                elif b.owner == 'e' and self.player.alive:
                    if abs(b.x - self.player.x) < 20 and b.y > self.player.y - 60:
                        if self.player.invincible == 0 and not self.player.god_mode:
                            self.player.hp -= 15
                            if self.player.hp < 0:
                                self.player.hp = 0
                            self.player.invincible = 30
                            self.shake[0] += 10
                            if 'hit' in sounds:
                                sounds['hit'].play()
                        b.alive = False
                if not b.alive:
                    self.bullets.remove(b)

            if not self.enemies and not self.sandbox_mode:
                self.spawn_wave()

            for e in self.enemies:
                if e.is_vegetable:
                    e.update()
                    continue
                dist = self.player.x - e.x
                e.facing = 1 if dist > 0 else -1
                if e.ai in ['melee', 'tank', 'boss']:
                    if abs(dist) > 30:
                        e.vx = e.facing * e.speed
                    elif abs(dist) < 40 and self.player.alive and self.player.invincible == 0 and not self.player.god_mode:
                        self.player.hp -= 20 if e.ai == 'boss' else 10
                        if self.player.hp < 0:
                            self.player.hp = 0
                        self.player.invincible = 30
                        if 'hit' in sounds:
                            sounds['hit'].play()
                else:
                    if abs(dist) > 300:
                        e.vx = e.facing * e.speed
                    elif abs(dist) < 150:
                        e.vx = -e.facing * e.speed
                    else:
                        e.vx = 0
                        e.shoot(self.bullets, self.particles, [0])
                e.update()

            for p in self.particles[:]:
                p.update()
                if p.life <= 0:
                    self.particles.remove(p)

        elif self.state == "GAME_OVER":
            self.go_timer += 1
            if self.go_phase == 0:
                if self.go_timer > 30:
                    self.go_phase = 1
                    self.go_timer = 0
                    for _ in range(20):
                        self.heart_particles.append(Particle(WIDTH // 2, HEIGHT // 2 - 50,
                                                             HEART_COLOR, random.randint(3, 8), 90, 'phys'))
            elif self.go_phase == 1:
                if self.go_timer > 60:
                    self.go_phase = 2
                    self.go_timer = 0
                for p in self.heart_particles[:]:
                    p.update()
                    if p.life <= 0:
                        self.heart_particles.remove(p)
            elif self.go_phase == 2:
                self.go_text_alpha = min(255, self.go_text_alpha + 5)
                if self.go_timer > 120:
                    self.go_phase = 3
                    self.go_timer = 0
            elif self.go_phase == 3:
                act = self.go_btn.update(events)
                if act == "menu":
                    self.state = "MENU"

    def draw(self):
        sx = random.randint(-int(self.shake[0]), int(self.shake[0]))
        cx = self.cam_x - sx
        screen.fill(BLACK)

        if self.warn_language:
            t = font_big.render("SWITCH TO ENGLISH!", True, RED)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 50))

        if self.state == "MENU":
            draw_background(screen, 0)
            t = font_big.render("POLICE vs TERRORISTS", True, BLUE)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 80))
            for b in self.m_btns:
                b.draw(screen)

        elif self.state == "SPRITES":
            draw_background(screen, 0)
            t = font_big.render("SPRITES INFO", True, BLUE)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 50))
            lines = [
                "Игрок (FBI): синий стикмен (оригинальный)",
                "Террорист (ближний бой): красный, без оружия",
                "Стрелок: оранжевый, с автоматом",
                "Тяжёлый: серый, с пулемётом",
                "Босс: фиолетовый, тяжёлый",
                "Овощ: коричневый, неподвижный"
            ]
            y = 150
            for line in lines:
                txt = font_tut.render(line, True, WHITE)
                screen.blit(txt, (50, y))
                y += 40
            self.sprites_btn.draw(screen)

        elif self.state == "LOADING":
            pygame.draw.rect(screen, (0, 0, 0), (0, 0, WIDTH, HEIGHT))
            t = font_tut.render(f"LOADING... {self.loading_progress}%", True, BLUE)
            screen.blit(t, (50, HEIGHT - 100))
            pygame.draw.rect(screen, BLUE, (50, HEIGHT - 70, 4 * self.loading_progress, 10))

        elif self.state == "CUTSCENE_INTRO":
            draw_background(screen, 0)
            lines = [
                "Город в осаде террористов.",
                "Вы - элитный агент FBI.",
                "Ваша задача: ликвидировать всех врагов.",
                "Вперёд, офицер!"
            ]
            for i, line in enumerate(lines):
                alpha = min(255, max(0, (self.cutscene_timer - i * 30) * 3))
                if alpha > 0:
                    t = font_tut.render(line, True, (BLUE[0], BLUE[1], BLUE[2], alpha))
                    screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 200 + i * 40))

        elif self.state == "CUTSCENE_BOSS":
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(180)
            overlay.fill(BLACK)
            screen.blit(overlay, (0, 0))
            t = font_big.render(self.cutscene_text, True, RED)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, HEIGHT // 2 - 50))
            t2 = font_tut.render("ПРИГОТОВЬСЯ!", True, GOLD)
            screen.blit(t2, (WIDTH // 2 - t2.get_width() // 2, HEIGHT // 2 + 20))

        elif self.state == "SHOP":
            screen.fill((20, 20, 30))
            t = font_big.render("UPGRADES", True, BLUE)
            screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 50))
            inf = font_tut.render(f"SOULS: {self.souls}", True, GOLD)
            screen.blit(inf, (WIDTH // 2 - inf.get_width() // 2, 130))
            for b in self.s_btns:
                b.draw(screen)

        elif self.state == "TUTORIAL":
            draw_background(screen, 0)
            lines = ["HOW TO PLAY:",
                     "WASD / ARROWS - Move & Jump",
                     "SHIFT - Dash",
                     "MOUSE - Shoot",
                     "1-4 Change Weapon",
                     "R - Reload",
                     "",
                     "PRESS [SPACE] TO START"]
            for i, l in enumerate(lines):
                c = GOLD if "SPACE" in l else WHITE
                t = font_tut.render(l, True, c)
                screen.blit(t, (WIDTH // 2 - t.get_width() // 2, 150 + i * 40))

        elif self.state in ["GAME", "FADE_OUT"]:
            draw_background(screen, cx)
            self.player.draw(screen, cx)
            for e in self.enemies:
                e.draw(screen, cx)
            for b in self.bullets:
                b.draw(screen, cx)
            for p in self.particles:
                p.draw(screen, cx)

            max_w = 300
            cur_w = max_w * (self.player.hp / self.player.max_hp)
            pygame.draw.rect(screen, (50, 0, 0), (20, 20, max_w, 25))
            pygame.draw.rect(screen, RED, (20, 20, cur_w, 25))
            pygame.draw.rect(screen, WHITE, (20, 20, max_w, 25), 2)
            hp_txt = font_ui.render(f"{int(self.player.hp)} / {int(self.player.max_hp)}", True, WHITE)
            screen.blit(hp_txt, (30, 24))

            cur = self.player.cur_mag[self.player.weapon]
            if self.inf_ammo:
                cur = "INF"
            txt = font_tut.render(f"AMMO: {cur} | WAVE: {self.wave} | KILLS: {self.kills}", True, WHITE)
            screen.blit(txt, (20, 60))

            if self.sandbox_mode:
                sb = font_small.render("SANDBOX: [G] GOD | [I] INF AMMO | [R-CLICK] SPAWN | [V] VEGETABLE | [C] CLEAR", True, NEON_GREEN)
                screen.blit(sb, (WIDTH // 2 - sb.get_width() // 2, HEIGHT - 30))

            music_player.draw(screen)

            if self.state == "FADE_OUT":
                fade = pygame.Surface((WIDTH, HEIGHT))
                fade.fill(BLACK)
                fade.set_alpha(self.fade_alpha)
                screen.blit(fade, (0, 0))

        elif self.state == "GAME_OVER":
            overlay = pygame.Surface((WIDTH, HEIGHT))
            overlay.set_alpha(200)
            overlay.fill(BLACK)
            screen.blit(overlay, (0, 0))

            if self.go_phase == 0:
                draw_heart(screen, WIDTH // 2, HEIGHT // 2 - 50, 3, broken=False)
            elif self.go_phase == 1:
                for p in self.heart_particles:
                    p.draw(screen, 0)
                draw_heart(screen, WIDTH // 2, HEIGHT // 2 - 50, 3, broken=True)
            elif self.go_phase == 2:
                txt = font_big.render("ТЫ БЫЛ СИЛЁН,", True, (*GOLD, self.go_text_alpha))
                txt2 = font_big.render("НО НЕДОСТАТОЧНО...", True, (*GOLD, self.go_text_alpha))
                screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, HEIGHT // 2 - 60))
                screen.blit(txt2, (WIDTH // 2 - txt2.get_width() // 2, HEIGHT // 2))
            elif self.go_phase == 3:
                lines = [
                    f"ВОЛНА: {self.wave}",
                    f"УБИТО ВРАГОВ: {self.kills}",
                    f"СОБРАНО ДУШ: {self.souls}",
                    f"РЕКОРД: {self.high_score}",
                    ""
                ]
                y = HEIGHT // 2 - 100
                for line in lines:
                    t = font_tut.render(line, True, WHITE)
                    screen.blit(t, (WIDTH // 2 - t.get_width() // 2, y))
                    y += 40
                self.go_btn.draw(screen)

            esc_txt = font_ui.render("Press ESC to menu", True, (100, 100, 100))
            screen.blit(esc_txt, (10, HEIGHT - 30))

# ==========================================
# === 7. ЗАПУСК ===
# ==========================================
game = Game()
music_player = VinylPlayer()

while True:
    game.update()
    game.draw()
    pygame.display.flip()
    clock.tick(FPS)