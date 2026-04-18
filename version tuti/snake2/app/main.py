# ═══════════════════════════════════════════════════════════════════════════
# IMPORTS
# ═══════════════════════════════════════════════════════════════════════════
import pygame
import json
import random
import os
import sys
import math
import struct
import array

# ═══════════════════════════════════════════════════════════════════════════
# CONSTANTES FIJAS DE DISEÑO
# ═══════════════════════════════════════════════════════════════════════════
COLS   = 30
ROWS   = 25
FPS    = 60

INITIAL_LENGTH  = 5
DELTAS    = {'UP':(0,-1),'DOWN':(0,1),'LEFT':(-1,0),'RIGHT':(1,0)}
OPPOSITES = {'UP':'DOWN','DOWN':'UP','LEFT':'RIGHT','RIGHT':'LEFT'}

TICK_BY_LEVEL  = {1: 0.15, 2: 0.12, 3: 0.10}
TIME_PER_LEVEL = {1: 60,   2: 90,   3: 120}
SCORE_MULT     = {1: 1.0,  2: 1.5,  3: 2.0}

NIVEL2_COORDS = [
    (5,5),(5,6),(5,7),(6,7),
    (24,17),(24,18),(24,19),(23,19),
]

SNAKE_COLORS = {
    1: ((  0, 230, 110), ( 50, 145, 255)),
    2: ((255, 130,   0), (210,  55, 230)),
    3: ((  0, 225, 245), (255, 215,  25)),
}

# ── Paleta ──────────────────────────────────────────────────────────────────
BLACK      = (  0,   0,   0)
WHITE      = (255, 255, 255)
DARK_BG    = ( 10,  12,  20)
PANEL_BG   = ( 18,  22,  36)
PANEL_BG2  = ( 24,  30,  48)
BORDER_CLR = ( 42,  52,  76)
ACCENT     = (  0, 210, 160)
ACCENT2    = ( 80, 160, 255)
GOLD       = (255, 200,  55)
RED_CLR    = (255,  65,  65)
DIM_TEXT   = (100, 120, 155)
CYAN_CLR   = (  0, 255, 255)
MAGENTA_CLR= (255,   0, 255)

# ═══════════════════════════════════════════════════════════════════════════
# ESTADO DE RESOLUCIÓN  — objeto singleton mutable, siempre actualizado
# ═══════════════════════════════════════════════════════════════════════════
class _Screen:
    """Contenedor de todas las dimensiones que cambian con la resolución."""
    W       = 800
    H       = 600
    CS      = 20    # cell size
    GW      = 600   # game width
    GH      = 500   # game height
    HH      = 100   # hud height
    OX      = 0     # offset X para centrar tablero
    FS      = False # fullscreen

    @classmethod
    def apply(cls, w, h):
        cell_w = w // COLS
        cell_h = h * ROWS // (ROWS * ROWS + ROWS * 5)   # reserva ~16% para HUD
        # método más robusto: 5 filas HUD + 25 juego = 30 filas totales
        cell   = max(8, min(w // COLS, h // (ROWS + 5)))
        cls.W  = w;   cls.H  = h
        cls.CS = cell
        cls.GW = cell * COLS
        cls.GH = cell * ROWS
        cls.HH = h - cls.GH
        cls.OX = (w - cls.GW) // 2

SCR = _Screen
SCR.apply(800, 600)

# ═══════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════
def _font(size: int, bold=False):
    size = max(10, size)
    for name in ('consolas','couriernew','ubuntumono','dejavusansmono',None):
        try:
            if name: return pygame.font.SysFont(name, size, bold=bold)
            return pygame.font.Font(None, max(14, size + 4))
        except Exception:
            continue
    return pygame.font.Font(None, 28)


def sc(n):
    """Escala n desde base-20 a cell size actual."""
    return max(1, int(n * SCR.CS / 20))



# ── Sistema de Partículas ─────────────────────────────────────────────────
class Particle:
    def __init__(self, pos, vel, color, life, size):
        self.pos   = list(pos)
        self.vel   = list(vel)
        self.color = color
        self.life  = life
        self.total_life = life
        self.size  = size

    def update(self, dt):
        self.pos[0] += self.vel[0] * dt * 60
        self.pos[1] += self.vel[1] * dt * 60
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        alpha = int((self.life / self.total_life) * 200)
        s = pygame.Surface((int(self.size*2), int(self.size*2)), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, alpha), (int(self.size), int(self.size)), int(self.size))
        surface.blit(s, (int(self.pos[0]-self.size), int(self.pos[1]-self.size)))

class ParticleSystem:
    def __init__(self):
        self.particles = []

    def emit(self, pos, color, count=1, speed=1.5, life=0.5, size=3):
        for _ in range(count):
            angle = random.uniform(0, math.pi*2)
            s = random.uniform(0.5, speed)
            vx = math.cos(angle) * s
            vy = math.sin(angle) * s
            self.particles.append(Particle(pos, (vx, vy), color, life, size))

    def update(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]

    def draw(self, surface):
        for p in self.particles:
            p.draw(surface)

    def clear(self):
        self.particles = []

# ── Transiciones y UI Premium ─────────────────────────────────────────────
class TransitionManager:
    def __init__(self):
        self.alpha = 0
        self.target = 0
        self.mode = 'OUT' # 'IN' (de transparente a negro) o 'OUT' (de negro a transparente)
        self.active = False
        self.speed = 400.0
        self.callback = None

    def fade_to(self, speed=400.0, callback=None):
        self.active = True
        self.mode = 'IN'
        self.target = 255
        self.speed = speed
        self.callback = callback

    def update(self, dt):
        if not self.active: return
        if self.mode == 'IN':
            self.alpha = min(255, self.alpha + self.speed * dt)
            if self.alpha >= 255:
                if self.callback: 
                    self.callback()
                    self.callback = None
                self.mode = 'OUT'
                self.target = 0
        else:
            self.alpha = max(0, self.alpha - self.speed * dt)
            if self.alpha <= 0:
                self.active = False

    def draw(self, surface):
        if self.alpha > 0:
            draw_alpha(surface, (0, 0, 0), pygame.Rect(0, 0, SCR.W, SCR.H), alpha=int(self.alpha))

def draw_panel(surface, rect, bg=PANEL_BG, border=BORDER_CLR, bw=1, r=10):
    # Fondo con degradado sutil (Glass style)
    if rect.w <= 0 or rect.h <= 0: return
    draw_alpha(surface, bg, rect, alpha=235, r=r)
    pygame.draw.rect(surface, border, rect, bw, border_radius=r)
    # Brillo en el borde superior
    top_line = pygame.Rect(rect.x+r, rect.y, rect.w-r*2, 1)
    draw_alpha(surface, (255,255,255), top_line, alpha=40)

def draw_alpha(surface, color, rect, alpha=180, r=0):
    if rect.w <= 0 or rect.h <= 0: return
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    pygame.draw.rect(s, (*color[:3], alpha), (0, 0, rect.w, rect.h), border_radius=r)
    surface.blit(s, (rect.x, rect.y))

def draw_button(surface, rect, label, font, hover,
                accent=ACCENT, idle_bg=PANEL_BG2, text_color=WHITE):
    # Sombra
    sh = pygame.Rect(rect.x+sc(3), rect.y+sc(4), rect.w, rect.h)
    draw_alpha(surface, (2, 3, 8), sh, alpha=150, r=8)
    
    # Fondo base
    bg = tuple(min(255, c+30) for c in idle_bg) if hover else idle_bg
    alpha = 255 if hover else 210
    draw_alpha(surface, bg, rect, alpha=alpha, r=8)
    
    # Borde neón
    br_clr = accent if hover else BORDER_CLR
    bw = 2 if hover else 1
    pygame.draw.rect(surface, br_clr, rect, bw, border_radius=8)
    
    if hover:
        # Resplandor interno sutil
        draw_alpha(surface, accent, rect.inflate(-sc(4), -sc(4)), alpha=25, r=6)
        # Brillo animado (shimmer)
        t = pygame.time.get_ticks() / 1500.0
        shimmer_x = rect.x + (t % 1.0) * rect.w * 2 - rect.w
        shimmer_rect = pygame.Rect(shimmer_x, rect.y, sc(20), rect.h)
        s_intersect = shimmer_rect.clip(rect)
        if s_intersect.w > 0:
            draw_alpha(surface, (255,255,255), s_intersect, alpha=40, r=0)

    # Texto con sombra sutil
    t_surf = font.render(label, True, text_color)
    surface.blit(t_surf, (rect.centerx - t_surf.get_width()//2,
                         rect.centery - t_surf.get_height()//2))


def draw_heart(surface, cx, cy, size, filled):
    r   = max(2, size // 2)
    col = (220, 55, 75) if filled else (45, 55, 78)
    pygame.draw.circle(surface, col, (cx - r//2, cy), r//2)
    pygame.draw.circle(surface, col, (cx + r//2, cy), r//2)
    pygame.draw.polygon(surface, col,
                        [(cx-r, cy+r//4), (cx+r, cy+r//4), (cx, cy+r+r//2)])
    if filled:
        pygame.draw.circle(surface, (255,155,170),
                           (cx - r//3, cy - r//4), max(1, r//4))


def draw_gradient(surface, rect, top, bot):
    h = max(1, rect.h)
    for i in range(h):
        t  = i / (h-1) if h > 1 else 0
        c  = tuple(int(top[j] + (bot[j]-top[j])*t) for j in range(3))
        pygame.draw.line(surface, c,
                         (rect.x, rect.y+i), (rect.x+rect.w-1, rect.y+i))


def draw_neon_circle(surface, color, pos, radius, glow_layers=4):
    """Círculo con halo de brillo multicapa."""
    for i in range(glow_layers, 0, -1):
        a  = int(50 * i / glow_layers)
        gr = radius + sc(glow_layers + 3 - i)
        s  = pygame.Surface((gr*2+2, gr*2+2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*color, a), (gr+1, gr+1), gr)
        surface.blit(s, (pos[0]-gr-1, pos[1]-gr-1))
    pygame.draw.circle(surface, color, pos, radius)


# Estrellas fijas
_STAR_SEED = []
def _init_stars():
    global _STAR_SEED
    random.seed(314159)
    _STAR_SEED = [(random.randint(0,3000), random.randint(0,2000),
                   random.randint(1,2), random.randint(40,180))
                  for _ in range(160)]

def draw_stars(surface, panic=0.0):
    t = pygame.time.get_ticks() / 1000.0
    
    # Efecto de Nebulosa (Capas de color muy translúcidas y lentas)
    for i, col in enumerate([(15, 20, 45), (30, 15, 40), (10, 25, 40)]):
        ang = t * (0.05 + i*0.02)
        nx = SCR.W//2 + math.cos(ang) * sc(100)
        ny = SCR.H//2 + math.sin(ang * 0.8) * sc(80)
        # Dibujar un gran círculo suave
        s = pygame.Surface((sc(500), sc(500)), pygame.SRCALPHA)
        # Gradiente radial falso: múltiples círculos
        for r_step in range(10, 0, -1):
            alpha = int(12 / r_step)
            pygame.draw.circle(s, (*col, alpha), (sc(250), sc(250)), sc(25*r_step))
        surface.blit(s, (nx - sc(250), ny - sc(250)), special_flags=pygame.BLEND_ADD)

    for sx, sy, sr, sa in _STAR_SEED:
        x = sx % SCR.W;  y = sy % SCR.H
        
        # Aumentar brillo y añadir rojizo en pánico
        bright = min(255, sa + int(panic * 110))
        if panic > 0:
            c = (bright, sa // 2, sa // 3)
        else:
            c = (sa, sa, min(255, sa+55))
            
        pygame.draw.circle(surface, c, (x, y), sr)


# ═══════════════════════════════════════════════════════════════════════════
# EFECTOS
# ═══════════════════════════════════════════════════════════════════════════
class Effect:
    def __init__(self, duration):
        self.duration = duration
        self.timer    = 0.0
        self.applied  = False

    def apply(self, snake):   raise NotImplementedError
    def revert(self, snake):  raise NotImplementedError

    def update(self, snake, dt):
        if not self.applied:
            self.apply(snake);  self.applied = True
        self.timer += dt
        if self.timer >= self.duration:
            self.revert(snake);  return False
        return True

    def fraction(self):
        return max(0.0, 1.0 - self.timer / self.duration)


class SlowEffect(Effect):
    def __init__(self, duration=5.0):
        super().__init__(duration)
        self._orig = None

    def apply(self, snake):
        self._orig = snake.tick_interval
        snake.tick_interval = self._orig * 2.0

    def revert(self, snake):
        if self._orig is not None:
            snake.tick_interval = self._orig


# ═══════════════════════════════════════════════════════════════════════════
# MANZANAS
# ═══════════════════════════════════════════════════════════════════════════
_APPLE_COLS = {
    'normal': (255, 50, 70),
    'slow':   ( 50,140,255),
    'shrink': (195, 50,255),
    'life':   (255,195, 45),
}

class Apple:
    LIFETIME = 8.0

    def __init__(self, pos, points, kind):
        self.position = pos
        self.points   = points
        self.kind     = kind
        self.color    = _APPLE_COLS[kind]
        self.timer    = 0.0
        self.lifetime = self.LIFETIME
        self._pulse   = random.uniform(0, math.pi*2)

    def on_consume(self, snake): raise NotImplementedError

    def update(self, dt):
        self.timer  += dt
        self._pulse += dt * 3.8
        return self.timer < self.lifetime

    def draw(self, surface):
        cs = SCR.CS
        cx = self.position[0] * cs + SCR.OX + cs // 2
        cy = self.position[1] * cs + SCR.HH  + cs // 2
        
        # Animación de levitación y pulso
        bobbing = math.sin(self._pulse) * sc(3)
        radius  = max(4, int(cs//2 - 1 + math.sin(self._pulse * 0.8) * sc(1)))
        
        # Halo de brillo (Bloom)
        draw_neon_circle(surface, self.color, (cx, cy + bobbing), radius, glow_layers=3)
        
        # Cuerpo de la manzana
        pygame.draw.circle(surface, self.color, (cx, cy + bobbing), radius)
        # Brillo especular
        pygame.draw.circle(surface, WHITE, (cx - radius//3, cy + bobbing - radius//3), max(1, radius//4))

        # ícono
        self._icon(surface, cx, cy + bobbing, radius)

        # barra de vida
        frac  = 1.0 - self.timer / self.lifetime
        bw    = cs - sc(4)
        bx    = self.position[0] * cs + SCR.OX + sc(2)
        by    = self.position[1] * cs + SCR.HH  + cs - sc(5)
        pygame.draw.rect(surface, (25,30,45), pygame.Rect(bx, by, bw, sc(3)))
        bc = (70,220,120) if frac>0.5 else (255,160,40) if frac>0.25 else (220,50,50)
        if frac > 0:
            pygame.draw.rect(surface, bc,
                             pygame.Rect(bx, by, max(1,int(bw*frac)), sc(3)))

    def _icon(self, s, cx, cy, r): pass


class NormalApple(Apple):
    def __init__(self, p): super().__init__(p, 50, 'normal')
    def on_consume(self, snake): snake.grow()
    def _icon(self, s, cx, cy, r):
        pygame.draw.line(s,(60,200,60),(cx,cy-r),(cx+r//2,cy-r-r//2),sc(2))

class SlowApple(Apple):
    def __init__(self, p): super().__init__(p, 80, 'slow')
    def on_consume(self, snake): snake.apply_effect(SlowEffect(5.0))
    def _icon(self, s, cx, cy, r):
        d = max(2,r//3)
        pygame.draw.circle(s, WHITE, (cx,cy), d, 1)
        pygame.draw.line(s, WHITE, (cx,cy),(cx,cy-d), sc(2))
        pygame.draw.line(s, WHITE, (cx,cy),(cx+d//2,cy), sc(2))

class ShrinkApple(Apple):
    def __init__(self, p): super().__init__(p, 80, 'shrink')
    def on_consume(self, snake): snake.shrink(3)
    def _icon(self, s, cx, cy, r):
        d = max(2,r//3)
        pygame.draw.line(s, WHITE, (cx-d,cy),(cx+d,cy), sc(2))
        pygame.draw.polygon(s, WHITE, [(cx-d,cy),(cx-d-sc(3),cy-sc(2)),(cx-d-sc(3),cy+sc(2))])
        pygame.draw.polygon(s, WHITE, [(cx+d,cy),(cx+d+sc(3),cy-sc(2)),(cx+d+sc(3),cy+sc(2))])

class LifeApple(Apple):
    def __init__(self, p): super().__init__(p, 150, 'life')
    def on_consume(self, snake):
        if snake.lives < 3: snake.lives += 1
    def _icon(self, s, cx, cy, r):
        draw_heart(s, cx, cy, max(5,r), filled=True)


APPLE_CLASSES = [NormalApple, SlowApple, ShrinkApple, LifeApple]
APPLE_WEIGHTS = [0.60, 0.15, 0.15, 0.10]


class AppleSpawner:
    def __init__(self, max_apples=3):
        self.apples     = []
        self.max_apples = max_apples
        self.spawn_cd   = 0.0

    def spawn(self, game_map, snakes):
        free = game_map.get_free_pos(snakes, self.apples)
        if not free: return
        Cls = random.choices(APPLE_CLASSES, weights=APPLE_WEIGHTS, k=1)[0]
        self.apples.append(Cls(random.choice(free)))
        self.spawn_cd = 1.0

    def update(self, dt, game_map, snakes):
        self.spawn_cd = max(0.0, self.spawn_cd - dt)
        self.apples   = [a for a in self.apples if a.update(dt)]
        if len(self.apples) < self.max_apples and self.spawn_cd <= 0:
            self.spawn(game_map, snakes)

    def draw(self, surface):
        for a in self.apples: a.draw(surface)

    def clear(self):
        self.apples   = []
        self.spawn_cd = 0.0


# ═══════════════════════════════════════════════════════════════════════════
# MAPA
# ═══════════════════════════════════════════════════════════════════════════
class GameMap:
    BG_TOP   = (14, 46, 26);  BG_BOT   = ( 8, 30, 16)
    GRID_CLR = (20, 56, 34);  WALL_CLR = (48, 58, 72)
    WALL_IN  = (32, 40, 54);  OBS_CLR  = (62, 42, 84)
    OBS_IN   = (44, 28, 62);  OBS_EDGE = (120, 80,160)

    def __init__(self):
        self.obstacles = []
        self.grid      = []
        self.portals   = []  # [(c1,r1), (c2,r2)]
        self.zones     = []  # [{'type':'ICE'/'MUD', 'rect':(c,r,w,h), 'time':f}]
        self._bg       = None
        self._load_obstacles()
        self.bake()

    def update(self, dt):
        """Para mapas con elementos dinámicos."""
        pass

    def _build_grid(self):
        self.grid = [['E']*ROWS for _ in range(COLS)]
        for c in range(COLS):
            self.grid[c][0]      = 'W'
            self.grid[c][ROWS-1] = 'W'
        for r in range(ROWS):
            self.grid[0][r]      = 'W'
            self.grid[COLS-1][r] = 'W'
        for c,r in self.obstacles:
            if 0<=c<COLS and 0<=r<ROWS:
                self.grid[c][r] = 'O'

    def _load_obstacles(self):
        self.obstacles = []
        self._build_grid()

    def bake(self):
        """Pre-renderiza fondo+grilla+paredes. Llamar siempre que cambie la resolución."""
        cs = SCR.CS
        W, H, HH, OX, GW, GH = SCR.W, SCR.H, SCR.HH, SCR.OX, SCR.GW, SCR.GH
        surf = pygame.Surface((W, H))
        surf.fill(DARK_BG)

        # gradiente área de juego
        draw_gradient(surf, pygame.Rect(OX, HH, GW, GH), self.BG_TOP, self.BG_BOT)

        # cuadrícula
        for c in range(COLS+1):
            x = c*cs + OX
            pygame.draw.line(surf, self.GRID_CLR, (x, HH), (x, HH+GH))
        for r in range(ROWS+1):
            y = r*cs + HH
            pygame.draw.line(surf, self.GRID_CLR, (OX, y), (OX+GW, y))

        # paredes
        for c in range(COLS):
            for r in range(ROWS):
                if self.grid[c][r] == 'W':
                    rect = pygame.Rect(c*cs+OX, r*cs+HH, cs, cs)
                    pygame.draw.rect(surf, self.WALL_CLR, rect)
                    pygame.draw.rect(surf, self.WALL_IN,  rect.inflate(-sc(4),-sc(4)))
                    pygame.draw.rect(surf, (68,80,100),   rect, 1)

        # bandas laterales oscuras
        if OX > 0:
            pygame.draw.rect(surf, DARK_BG, pygame.Rect(0, HH, OX, GH))
            pygame.draw.rect(surf, DARK_BG, pygame.Rect(OX+GW, HH, W-OX-GW, GH))

        self._bg = surf

    def is_wall(self, pos):
        c,r = pos
        if c<0 or c>=COLS or r<0 or r>=ROWS: return True
        return self.grid[c][r] == 'W'

    def is_obstacle(self, pos):
        c,r = pos
        return 0<=c<COLS and 0<=r<ROWS and self.grid[c][r]=='O'

    def get_free_pos(self, snakes, apples):
        occ = set()
        for s in snakes:
            if s.alive: occ.update(s.body)
        for a in apples: occ.add(a.position)
        for p in self.portals: occ.add(p)
        return [(c,r) for c in range(1,COLS-1) for r in range(1,ROWS-1)
                if self.grid[c][r]=='E' and (c,r) not in occ]

    def spawn_portals(self, snakes, apples):
        free = self.get_free_pos(snakes, apples)
        if len(free) >= 2:
            self.portals = random.sample(free, 2)
        else:
            self.portals = []

    def draw(self, surface, time_left=60.0):
        surface.blit(self._bg, (0,0))
        cs = SCR.CS
        t  = pygame.time.get_ticks() / 1000.0

        # Rejilla Digital Reactiva (Fondo dinámico)
        for x in range(COLS):
            for y in range(ROWS):
                # Pulso basado en tiempo y posición para efecto de onda
                dist = math.sqrt((x-COLS//2)**2 + (y-ROWS//2)**2)
                pulse = math.sin(t*3 - dist*0.5) * 5 + 5
                rect = pygame.Rect(SCR.OX + x*cs, SCR.HH + y*cs, cs, cs)
                pygame.draw.rect(surface, (15, 20, 35 + int(pulse)), rect, 1)

        # Overlay de Pánico (Rojo parpadeante si < 10s)
        if time_left < 10:
            panic_alpha = int(abs(math.sin(t * 8)) * 50) + 10
            overlay = pygame.Surface((SCR.W, SCR.H), pygame.SRCALPHA)
            pygame.draw.rect(overlay, (220, 0, 0, panic_alpha), 
                             pygame.Rect(SCR.OX, SCR.HH, SCR.GW, SCR.GH))
            surface.blit(overlay, (0, 0))

        # Zonas de Terreno
        for z in self.zones:
            zt = z['type']
            zc, zr, zw, zh = z['rect']
            color = (180, 220, 255) if zt == 'ICE' else (139, 69, 19)
            alpha = 60 if zt == 'ICE' else 80
            rect = pygame.Rect(zc*cs+SCR.OX, zr*cs+SCR.HH, zw*cs, zh*cs)
            draw_alpha(surface, color, rect, alpha=alpha)
            pygame.draw.rect(surface, color, rect, 1)

        for c,r in self.obstacles:
            rect = pygame.Rect(c*cs+SCR.OX, r*cs+SCR.HH, cs, cs)
            pygame.draw.rect(surface, self.OBS_CLR,  rect)
            pygame.draw.rect(surface, self.OBS_IN,   rect.inflate(-sc(4),-sc(4)))
            pygame.draw.rect(surface, self.OBS_EDGE, rect, 1)
            mx,my = rect.centerx, rect.centery
            d = sc(3)
            pygame.draw.line(surface,self.OBS_EDGE,(mx-d,my-d),(mx+d,my+d),1)
            pygame.draw.line(surface,self.OBS_EDGE,(mx+d,my-d),(mx-d,my+d),1)

        # Portales
        t = pygame.time.get_ticks() / 1000.0
        for i, (c,r) in enumerate(self.portals):
            cx = c*cs + SCR.OX + cs//2
            cy = r*cs + SCR.HH + cs//2
            color = (0, 255, 255) if i == 0 else (255, 0, 255) # Cian y Magenta
            glow = int(abs(math.sin(t*5)) * sc(6))
            draw_neon_circle(surface, color, (cx, cy), cs//2-sc(2)+glow//2, glow_layers=2)
            pygame.draw.circle(surface, color, (cx, cy), cs//2-sc(4))
            pygame.draw.circle(surface, WHITE, (cx, cy), cs//2-sc(6), 1)


class Level1Map(GameMap):
    BG_TOP=(14,48,26); BG_BOT=(8,32,16); GRID_CLR=(20,58,34)
    WALL_CLR=(50,66,58); WALL_IN=(34,48,40)
    def _load_obstacles(self): 
        self.obstacles=[]
        self._build_grid()
        self.spawn_portals([], [])
        # Zonas fijas para Nivel 1
        self.zones = [
            {'type': 'ICE', 'rect': (5, 5, 4, 4)},
            {'type': 'MUD', 'rect': (18, 15, 5, 4)}
        ]

class Level2Map(GameMap):
    BG_TOP=(18,18,40); BG_BOT=(10,10,28); GRID_CLR=(26,28,52)
    WALL_CLR=(55,55,85); WALL_IN=(38,38,62)
    OBS_CLR=(65,44,88); OBS_IN=(46,30,66); OBS_EDGE=(140,95,180)
    def _load_obstacles(self): 
        self.obstacles=list(NIVEL2_COORDS)
        self._build_grid()
        self.spawn_portals([], [])
        self.zones = []

    def update(self, dt):
        # Actualizar temporizadores de zonas
        for z in self.zones[:]:
            z['time'] -= dt
            if z['time'] <= 0: self.zones.remove(z)
        
        # Probabilidad de generar nueva zona (aprox cada 4 segundos)
        if random.random() < dt * 0.25 and len(self.zones) < 3:
            t = random.choice(['ICE', 'MUD'])
            w, h = random.randint(3, 6), random.randint(3, 6)
            c = random.randint(2, COLS - w - 2)
            r = random.randint(2, ROWS - h - 2)
            # Solo si no hay obstáculos significativos (simplificado: solo check esquina)
            if self.grid[c][r] == 'E':
                self.zones.append({'type': t, 'rect': (c, r, w, h), 'time': random.uniform(5, 10)})


class Level3Map(GameMap):
    BG_TOP=(14,10,34); BG_BOT=(8,6,22); GRID_CLR=(20,18,48)
    WALL_CLR=(52,48,85); WALL_IN=(36,32,62)
    OBS_CLR=(78,24,58); OBS_IN=(55,14,40); OBS_EDGE=(210,70,140)
    def _load_obstacles(self):
        random.seed(42)
        spawns = [(5,12),(24,12)]
        obs = []
        self.obs_data = [] # List of {'pos': (c,r), 'dir': (dc,dr)}
        attempts = 0
        while len(self.obs_data)<5 and attempts<600:
            attempts+=1
            c=random.randint(2,COLS-3); r=random.randint(2,ROWS-3)
            if (c,r) not in obs and all(math.hypot(c-sx,r-sy)>=4 for sx,sy in spawns):
                obs.append((c,r))
                d = random.choice([(0,1),(0,-1),(1,0),(-1,0)])
                self.obs_data.append({'pos': [c,r], 'dir': d})
        
        self.obstacles = [tuple(o['pos']) for o in self.obs_data]
        self._build_grid()
        self.spawn_portals([], [])
        self.tick_timer = 0.0
        self.tick_interval = 0.5 # Velocidad de los obstáculos

    def update(self, dt):
        self.tick_timer += dt
        if self.tick_timer >= self.tick_interval:
            self.tick_timer = 0.0
            self._move_obstacles()

    def _move_obstacles(self):
        for o in self.obs_data:
            # 15% de probabilidad de cambiar de dirección aleatoriamente
            if random.random() < 0.15:
                o['dir'] = random.choice([(0,1),(0,-1),(1,0),(-1,0)])
            
            c, r = o['pos']
            dc, dr = o['dir']
            nc, nr = c + dc, r + dr
            
            # Rebotar contra paredes (W)
            if nc <= 0 or nc >= COLS-1 or nr <= 0 or nr >= ROWS-1:
                o['dir'] = random.choice([(0,1),(0,-1),(1,0),(-1,0)])
                continue
            
            o['pos'] = [nc, nr]
        
        self.obstacles = [tuple(o['pos']) for o in self.obs_data]
        self._build_grid()


# ═══════════════════════════════════════════════════════════════════════════
# SERPIENTE
# ═══════════════════════════════════════════════════════════════════════════
class Snake:
    def __init__(self, player_id, name, spawn_pos, level=1):
        self.player_id  = player_id
        self.name       = (name[:12] if name else '') or \
                          ('User 1' if player_id==0 else 'User 2')
        self.spawn_pos  = spawn_pos
        self.lives      = 3
        self.score      = 0
        self.alive      = True
        self.effects    = []
        self.level      = level
        self.color      = SNAKE_COLORS.get(level, SNAKE_COLORS[1])[player_id]
        self._base_tick = TICK_BY_LEVEL.get(level, 0.15)
        self.tick_interval = self._base_tick
        self.tick_timer = 0.0
        self.pending_growth = 0
        self._flash     = 0.0     # tiempo de flash de muerte
        self._score_pop = []      # [(texto, x, y, timer)]
        self.portal_cooldown = 0.0
        self.immunity_timer  = 0.0
        self.combo_timer     = 0.0
        self.combo_count     = 0
        self.terrain_mult    = 1.0
        
        # Sistema de Combos
        self.combo_count = 0
        self.combo_timer = 0.0

        d = 'RIGHT' if player_id==0 else 'LEFT'
        dx,dy = DELTAS[d]
        self.body      = [(spawn_pos[0]-dx*i, spawn_pos[1]-dy*i)
                          for i in range(INITIAL_LENGTH)]
        self.direction = d
        self.next_dir  = d

    def set_direction(self, nd):
        if nd and nd != OPPOSITES[self.direction]:
            self.next_dir = nd

    def move(self):
        self.direction = self.next_dir
        dx,dy = DELTAS[self.direction]
        hx,hy = self.body[0]
        self.body.insert(0, (hx+dx, hy+dy))
        if self.pending_growth > 0: self.pending_growth -= 1
        else: self.body.pop()

    def grow(self):       self.pending_growth += 1
    def shrink(self, n):
        for _ in range(n):
            if len(self.body)>1: self.body.pop()

    def lose_life(self):
        self._flash = 0.4
        self.lives -= 1
        if self.lives <= 0: self.lives=0; self.alive=False
        self._reset_body()

    def add_score_popup(self, points):
        if not self.body: return
        cs = SCR.CS
        px = self.body[0][0]*cs + SCR.OX + cs//2
        py = self.body[0][1]*cs + SCR.HH
        self._score_pop.append([f'+{points}', px, py, 1.2, False])

    def add_combo_popup(self, text):
        if not self.body: return
        cs = SCR.CS
        px = self.body[0][0]*cs + SCR.OX + cs//2
        py = self.body[0][1]*cs + SCR.HH - sc(15)
        self._score_pop.append([text, px, py, 1.8, True])

    def _reset_body(self):
        d = 'RIGHT' if self.player_id==0 else 'LEFT'
        dx,dy = DELTAS[d]
        self.body  = [(self.spawn_pos[0]-dx*i, self.spawn_pos[1]-dy*i)
                      for i in range(INITIAL_LENGTH)]
        self.direction = d;  self.next_dir = d
        self.pending_growth = 0
        for e in self.effects: e.revert(self)
        self.effects = []
        self.tick_interval = self._base_tick
        self.combo_count = 0
        self.combo_timer = 0.0
        self.immunity_timer = 0.0

    def set_level(self, level):
        self.level = level
        self._base_tick    = TICK_BY_LEVEL.get(level, 0.15)
        self.tick_interval = self._base_tick
        self.color         = SNAKE_COLORS.get(level, SNAKE_COLORS[1])[self.player_id]

    def reverse(self):
        """Invierte la serpiente al rebotar."""
        if len(self.body) < 2: return
        self.body.reverse()
        # Determinar nueva dirección basada en los dos primeros segmentos tras invertir
        dx = self.body[0][0] - self.body[1][0]
        dy = self.body[0][1] - self.body[1][1]
        for d, (ddx, ddy) in DELTAS.items():
            if ddx == dx and ddy == dy:
                self.direction = d
                self.next_dir = d
                break

    def apply_effect(self, effect):
        self.effects.append(effect)

    def update(self, dt, particle_system=None):
        if not self.alive: return
        if self._flash > 0: self._flash = max(0.0, self._flash-dt)
        if self.portal_cooldown > 0: self.portal_cooldown = max(0.0, self.portal_cooldown-dt)
        if self.immunity_timer > 0: self.immunity_timer = max(0.0, self.immunity_timer-dt)
        if self.combo_timer > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo_count = 0
        
        self.tick_timer += dt
        
        # Emitir partículas de estela (neon dust)
        if self.body and particle_system:
            cs = SCR.CS
            cx = self.body[0][0]*cs + SCR.OX + cs//2
            cy = self.body[0][1]*cs + SCR.HH + cs//2
            # Emitir desde el centro de la cabeza con ligero desplazamiento aleatorio
            particle_system.emit((cx+random.randint(-2,2), cy+random.randint(-2,2)), 
                                 self.color, count=1, speed=0.5, life=0.4, size=sc(2))

        # Ajustar velocidad según terreno
        current_tick = self.tick_interval * self.terrain_mult
        
        if self.tick_timer >= current_tick:
            self.tick_timer = 0.0
            self.move()
        self.effects = [e for e in self.effects if e.update(self, dt)]
        # actualizar popups
        for i in range(len(self._score_pop)):
            p = self._score_pop[i]
            p[2] -= dt * 30 # subir
            p[3] -= dt      # tiempo
        self._score_pop = [p for p in self._score_pop if p[3] > 0]

    def draw(self, surface):
        if not self.alive: return
        cs   = SCR.CS
        t    = pygame.time.get_ticks()/1000.0
        n    = len(self.body)
        col  = self.color
        flash = self._flash > 0 and (int(self._flash*16)%2==0)
        
        # Aura de Inmunidad
        if self.immunity_timer > 0:
            hx, hy = self.body[0][0]*cs + SCR.OX + cs//2, self.body[0][1]*cs + SCR.HH + cs//2
            pulse = int(abs(math.sin(t*10))*sc(4))
            draw_neon_circle(surface, (255, 255, 255), (hx, hy), radius=cs//2+sc(2)+pulse, glow_layers=2)

        for i,(c,r) in enumerate(self.body):
            cx = c*cs + SCR.OX + cs//2
            cy = r*cs + SCR.HH  + cs//2
            
            # El cuerpo se va haciendo más pequeño y transparente hacia la cola
            size_mult = 1.0 - (i/n) * 0.3
            rad = max(3, int((cs//2 - 1) * size_mult))
            
            if flash:
                pygame.draw.circle(surface, WHITE, (cx,cy), rad)
                continue

            # Color con pulso neón
            pulse = math.sin(t*8 - i*0.4) * 0.15 + 0.85
            seg_col = tuple(min(255, int(ch * pulse * (1.0 - (i/n)*0.4))) for ch in col)

            if i == 0:
                # CABEZA PREMIUM
                hc = tuple(min(255, ch + 60) for ch in seg_col)
                draw_neon_circle(surface, hc, (cx, cy), rad + sc(1), glow_layers=3)
                pygame.draw.circle(surface, hc, (cx, cy), rad)

                # Ojos con reflejo
                odx, ody = DELTAS[self.direction]
                perp = (-ody, odx)
                for sign in (+1, -1):
                    ex = cx + odx*(rad-sc(2)) + perp[0]*sign*sc(3)
                    ey = cy + ody*(rad-sc(2)) + perp[1]*sign*sc(3)
                    pygame.draw.circle(surface, WHITE, (int(ex), int(ey)), sc(3))
                    pygame.draw.circle(surface, BLACK, (int(ex), int(ey)), sc(1.5))
                    # Reflejo pequeño
                    pygame.draw.circle(surface, WHITE, (int(ex-sc(1)), int(ey-sc(1))), sc(1))
                    
                # lengua animada
                if int(t*5)%4 < 2 and not self.effects:
                    tip  = (cx+odx*(rad+sc(5)), cy+ody*(rad+sc(5)))
                    base_pt = (cx+odx*rad, cy+ody*rad)
                    pygame.draw.line(surface,(220,40,40), base_pt, tip, sc(2))
                    pygame.draw.circle(surface,(220,40,40), (tip[0]-ody*sc(2), tip[1]+odx*sc(2)), sc(1))
                    pygame.draw.circle(surface,(220,40,40), (tip[0]+ody*sc(2), tip[1]-odx*sc(2)), sc(1))
            else:
                # CUERPO CON CONEXIÓN SUAVE
                # Dibujar una línea pequeña que conecte con el segmento anterior
                prev_c, prev_r = self.body[i-1]
                # Solo conectar si no han saltado por un portal (distancia > 1)
                if abs(c - prev_c) <= 1 and abs(r - prev_r) <= 1:
                    pcx = prev_c*cs + SCR.OX + cs//2
                    pcy = prev_r*cs + SCR.HH + cs//2
                    pygame.draw.line(surface, seg_col, (cx, cy), (pcx, pcy), rad*2)
                
                pygame.draw.circle(surface, seg_col, (cx, cy), rad)
                
                # Brillo sutil en el centro del segmento
                inner_col = tuple(min(255, ch + 40) for ch in seg_col)
                pygame.draw.circle(surface, inner_col, (cx, cy), rad//2)

        # anillo efecto activo + barra duración
        if self.effects:
            hx = self.body[0][0]*cs + SCR.OX + cs//2
            hy = self.body[0][1]*cs + SCR.HH  + cs//2
            pulse = int(abs(math.sin(t*4))*sc(4))
            pygame.draw.circle(surface, ACCENT2,
                               (hx,hy), cs//2+sc(3)+pulse, sc(2))
            # barra debajo de cabeza
            frac_e = self.effects[0].fraction()
            bw = cs - sc(2)
            bx = self.body[0][0]*cs + SCR.OX + sc(1)
            by = self.body[0][1]*cs + SCR.HH  - sc(6)
            pygame.draw.rect(surface,(25,30,50),pygame.Rect(bx,by,bw,sc(3)))
            pygame.draw.rect(surface,ACCENT2,
                             pygame.Rect(bx,by,max(1,int(bw*frac_e)),sc(3)))

        # puntos flotantes
        f_small = _font(max(10, sc(11)))
        f_med   = _font(max(14, sc(16)))
        for p_data in self._score_pop:
            txt, px, py, tm = p_data[0], p_data[1], p_data[2], p_data[3]
            is_combo = p_data[4] if len(p_data) > 4 else False
            alpha = min(255, int(tm * 230))
            
            if is_combo:
                # Color arcoíris para combo
                color = (int(127+127*math.sin(t*12)), int(127+127*math.sin(t*12+2)), int(127+127*math.sin(t*12+4)))
                s = f_med.render(txt, True, color)
            else:
                s = f_small.render(txt, True, GOLD)
            
            s.set_alpha(alpha)
            surface.blit(s, (int(px)-s.get_width()//2, int(py)))


# ═══════════════════════════════════════════════════════════════════════════
# COLISIONES
# ═══════════════════════════════════════════════════════════════════════════
class CollisionManager:
    @staticmethod
    def check_all(snake, other, game_map, apples, particle_system, sound_manager, shake_trigger, flash_trigger):
        if not snake.alive: return
        head = snake.body[0]

        # Teletransporte
        for i, p_pos in enumerate(game_map.portals):
            if head == p_pos and snake.portal_cooldown <= 0:
                dest_idx = 1 - i
                dest_pos = game_map.portals[dest_idx]
                
                # Efecto visual en origen
                cs = SCR.CS
                origin_px = (head[0]*cs + SCR.OX + cs//2, head[1]*cs + SCR.HH + cs//2)
                particle_system.emit(origin_px, (0, 255, 255) if i==0 else (255, 0, 255), count=15, speed=3)
                
                snake.body[0] = dest_pos
                snake.portal_cooldown = 1.0 # 1s de espera
                snake.immunity_timer  = 2.0 # 2s de inmunidad
                game_map.spawn_portals([snake, other], apples) # mover portales
                sound_manager.play_sfx('eat')
                flash_trigger(0.1)
                
                # Efecto visual en destino
                dest_px = (dest_pos[0]*cs + SCR.OX + cs//2, dest_pos[1]*cs + SCR.HH + cs//2)
                particle_system.emit(dest_px, (255, 0, 255) if i==0 else (0, 255, 255), count=15, speed=2)
                shake_trigger(6, 0.15)
                return False

        # Si es inmune, permite rebotar contra obstáculos en lugar de atravesarlos
        if snake.immunity_timer > 0:
            collision = False
            if game_map.is_wall(head) or game_map.is_obstacle(head): collision = True
            elif head in snake.body[1:]: collision = True
            elif other.alive and head in other.body: collision = True
            
            if collision:
                snake.reverse()
                sound_manager.play_sfx('collision')
                shake_trigger(8, 0.2)
                return False # No muere
        else:
            if game_map.is_wall(head) or game_map.is_obstacle(head):
                snake.lose_life();  return True
            if head in snake.body[1:]:
                snake.lose_life();  return True
            if other.alive and head in other.body:
                snake.lose_life();  return True

        for apple in apples[:]:
            if head == apple.position:
                apple.on_consume(snake)
                
                # Lógica de COMBO
                snake.combo_count += 1
                snake.combo_timer = 5.0
                final_points = apple.points
                
                if snake.combo_count == 3:
                    final_points *= 2
                    snake.add_combo_popup("¡COMBO X2!")
                    snake.combo_count = 0 # Reiniciar tras el gran premio o dejar que siga? Reiniciamos para claridad
                
                snake.score += final_points
                
                if isinstance(apple, LifeApple):
                    shake_trigger(8, 0.25) # Sacudida al ganar vida
                
                snake.add_score_popup(final_points)
                apples.remove(apple)
                return


# ═══════════════════════════════════════════════════════════════════════════
# PUNTUACIÓN
# ═══════════════════════════════════════════════════════════════════════════
class ScoreManager:
    def __init__(self):
        base = os.path.dirname(os.path.abspath(__file__))
        self.filepath = os.path.join(base, 'ranking.json')
        self.ranking  = []
        self.load()

    def load(self):
        try:
            if os.path.exists(self.filepath):
                with open(self.filepath,'r',encoding='utf-8') as f:
                    self.ranking = json.load(f)
            else: self.ranking = []
        except Exception: self.ranking = []

    def save(self):
        try:
            with open(self.filepath,'w',encoding='utf-8') as f:
                json.dump(self.ranking, f, indent=2, ensure_ascii=False)
        except Exception: pass

    def add_score(self, name, score, level):
        self.ranking.append({'name':name,'score':score,'level':level})
        self.ranking.sort(key=lambda x:x['score'], reverse=True)
        self.ranking = self.ranking[:10]
        self.save()

    def get_ranking(self): return list(self.ranking)


# ═══════════════════════════════════════════════════════════════════════════
# AUDIO
# ═══════════════════════════════════════════════════════════════════════════
class SoundManager:
    _instance = None
    def __new__(cls):
        if not cls._instance: cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if getattr(self,'_ready',False): return
        self._ready = True
        self.current_track = None
        self.volume = 0.3
        self.sfx    = {}
        self._generate_all_sfx()

    def _generate_all_sfx(self):
        """Genera efectos de sonido procedimentales."""
        self.sfx['eat']       = self._create_tone(880, 0.1, type='square', slide=200)
        self.sfx['collision'] = self._create_noise(0.2, volume=0.4)
        self.sfx['win']       = self._create_arpeggio([440, 554, 659, 880], 0.15)
        self.sfx['lose']      = self._create_tone(220, 0.6, type='sine', slide=-150)

    def _create_tone(self, freq, duration, type='sine', slide=0, volume=0.5, rate=44100):
        n = int(rate * duration)
        buf = array.array('h', [0]*n)
        for i in range(n):
            t = i / rate
            f = freq + slide * t
            if type == 'sine':
                v = math.sin(2 * math.pi * f * t)
            elif type == 'square':
                v = 1.0 if math.sin(2 * math.pi * f * t) > 0 else -1.0
            else: v = 0
            # Envelope (ataque y caída rápida)
            env = min(1.0, i/100) * (1.0 - i/n)
            buf[i] = int(v * volume * 32767 * env)
        return pygame.mixer.Sound(buffer=bytes(buf))

    def _create_noise(self, duration, volume=0.4, rate=44100):
        n = int(rate * duration)
        buf = array.array('h', [0]*n)
        for i in range(n):
            v = random.uniform(-1.0, 1.0)
            env = 1.0 - i/n
            buf[i] = int(v * volume * 32767 * env)
        return pygame.mixer.Sound(buffer=bytes(buf))

    def _create_arpeggio(self, freqs, note_dur, rate=44100):
        n = int(rate * note_dur * len(freqs))
        buf = array.array('h', [0]*n)
        for idx, f in enumerate(freqs):
            offset = int(idx * note_dur * rate)
            for i in range(int(note_dur * rate)):
                t = i / rate
                v = math.sin(2 * math.pi * f * t)
                env = (1.0 - i/(note_dur*rate))
                buf[offset + i] = int(v * 0.5 * 32767 * env)
        return pygame.mixer.Sound(buffer=bytes(buf))

    def play_music(self, level):
        if self.current_track: return
        rate = 44100
        dur  = 4.0 
        n    = int(rate * dur)
        buf  = array.array('h', [0]*n)
        
        base_f = [65.41, 49.00, 51.91, 43.65] 
        for i in range(n):
            t = i / rate
            step = int(t * 2) % len(base_f) 
            f = base_f[step]
            v = 0.6 * math.sin(2 * math.pi * f * t) + 0.3 * math.sin(4 * math.pi * f * t)
            env = 0.5 + 0.5 * abs(math.sin(2 * math.pi * 2 * t)) 
            buf[i] = int(v * 0.12 * 32767 * env)
            
        self.current_track = pygame.mixer.Sound(buffer=bytes(buf))
        self.current_track.play(-1)

    def stop_music(self):
        if self.current_track:
            self.current_track.stop()
            self.current_track = None

    def play_sfx(self, name):
        if name in self.sfx:
            try: self.sfx[name].play()
            except Exception: pass


# ═══════════════════════════════════════════════════════════════════════════
# HUD
# ═══════════════════════════════════════════════════════════════════════════
class HUD:
    MAX_LIVES = 3
    def __init__(self):
        self.f_sub = _font(sc(11))

    def draw(self, surface, p1, p2, timer, level):
        W, H, HH, OX, GW = SCR.W, SCR.H, SCR.HH, SCR.OX, SCR.GW
        
        # Fondo HUD con borde inferior neón
        draw_alpha(surface, (14, 18, 28), pygame.Rect(0, 0, W, HH), alpha=245)
        pygame.draw.line(surface, BORDER_CLR, (0, HH-1), (W, HH-1), 1)

        # Recordatorio Pausa
        rem = self.f_sub.render('ESC PARA PAUSA', True, DIM_TEXT)
        surface.blit(rem, (W - rem.get_width() - sc(20), HH//2 - rem.get_height()//2))

        # Panel central: Cronómetro y Nivel
        cw = sc(140)
        ch = HH - sc(20)
        cp = pygame.Rect(W//2-cw//2, sc(10), cw, ch)
        draw_panel(surface, cp, bg=(20, 26, 42), border=GOLD, r=12)

        f_big  = _font(sc(24), bold=True)
        f_lbl  = _font(sc(11))
        
        # Nivel
        lvl_s = f_lbl.render(f"NIVEL {level}", True, DIM_TEXT)
        surface.blit(lvl_s, (W//2-lvl_s.get_width()//2, cp.y + sc(6)))
        
        # Tiempo
        minutes = int(timer // 60)
        seconds = int(timer % 60)
        time_s  = f_big.render(f"{minutes:02d}:{seconds:02d}", True, WHITE if timer > 10 else RED_CLR)
        surface.blit(time_s, (W//2-time_s.get_width()//2, cp.y + sc(20)))

        # Paneles de Jugadores
        pw = (W - cw - sc(60)) // 2
        p1_rect = pygame.Rect(sc(20), sc(10), pw, ch)
        p2_rect = pygame.Rect(W - pw - sc(20), sc(10), pw, ch)

        self._draw_player_info(surface, p1_rect, p1, 'left')
        if p2: self._draw_player_info(surface, p2_rect, p2, 'right')

    def _draw_player_info(self, surface, rect, p, align):
        draw_panel(surface, rect, bg=(18, 22, 36), border=p.color, bw=1, r=10)
        
        pad = sc(12)
        f_med   = _font(sc(15), bold=True)
        f_small = _font(sc(12))
        hs      = sc(14) # heart size
        
        # nombre
        ns = f_med.render(p.name.upper(), True, p.color)
        nx = rect.x+pad if align=='left' else rect.right-ns.get_width()-pad
        surface.blit(ns, (nx, rect.y+sc(8)))

        # corazones
        hy = rect.y + sc(34)
        for i in range(self.MAX_LIVES):
            hx = (rect.x+pad+i*(hs+sc(4))+hs//2 if align=='left'
                  else rect.right-pad-(self.MAX_LIVES-1-i)*(hs+sc(4))-hs//2)
            draw_heart(surface, hx, hy, hs, filled=(i<p.lives))

        # score
        sc_s = f_small.render(f'{p.score:,} pts', True,
                               GOLD if p.score>0 else DIM_TEXT)
        sy = rect.y + sc(48)
        sx = rect.x+pad if align=='left' else rect.right-sc_s.get_width()-pad
        surface.blit(sc_s, (sx, sy))

        # indicador de efecto
        if p.alive and p.effects:
            ef = f_small.render('❄ LENTO', True, ACCENT2)
            ex = (rect.right-ef.get_width()-pad if align=='left'
                  else rect.x+pad)
            surface.blit(ef, (ex, sy))

        # eliminado
        if not p.alive:
            ov = f_small.render('ELIMINADO', True, RED_CLR)
            ox = rect.x+pad if align=='left' else rect.right-ov.get_width()-pad
            surface.blit(ov, (ox, sy))


# ═══════════════════════════════════════════════════════════════════════════
# PANTALLAS
# ═══════════════════════════════════════════════════════════════════════════

def _btn_layout(n_buttons, button_w_frac=0.35, button_h_frac=0.075,
                start_y_frac=0.52, gap_frac=0.10):
    """Genera n rectángulos de botones centrados, escalados a la resolución."""
    bw = max(160, int(SCR.W * button_w_frac))
    bh = max(34,  int(SCR.H * button_h_frac))
    gap = max(bh+8, int(SCR.H * gap_frac))
    cx  = SCR.W // 2
    y0  = int(SCR.H * start_y_frac)
    return [pygame.Rect(cx-bw//2, y0+i*gap, bw, bh) for i in range(n_buttons)], bh


# ── Menú Principal ────────────────────────────────────────────────────────
class MenuScreen:
    _LABELS = ['▶  Iniciar Juego','📖  Tutorial','🏆  Ver Ranking','✕  Salir']
    _ACTS   = ['start','tutorial','ranking','quit']

    def __init__(self): self._build()

    def _build(self):
        self.f_title = _font(max(28, SCR.H//9),  bold=True)
        self.f_sub   = _font(max(11, SCR.H//42))
        self.f_btn   = _font(max(13, SCR.H//34))
        rects, _ = _btn_layout(4, 0.34, 0.074, 0.44, 0.105)
        self.buttons = [
            {'rect':r,'label':l,'action':a,'hover':False}
            for r,l,a in zip(rects, self._LABELS, self._ACTS)
        ]
        self._anim = 0.0

    def handle_event(self, event, dt=0):
        self._anim += dt
        if event.type == pygame.MOUSEMOTION:
            for b in self.buttons: b['hover']=b['rect'].collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
            for b in self.buttons:
                if b['rect'].collidepoint(event.pos): return b['action']
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN: return 'start'
        return None

    def draw(self, surface):
        W,H = SCR.W, SCR.H
        surface.fill(DARK_BG)
        draw_stars(surface)
        t = pygame.time.get_ticks() / 1000.0

        # Rejilla digital de fondo (Pulsante)
        grid_size = sc(60)
        for x in range(0, W, grid_size):
            for y in range(0, H, grid_size):
                dist = math.sqrt((x-W//2)**2 + (y-H//2)**2)
                pulse = math.sin(t*2 - dist*0.005) * 15 + 15
                pygame.draw.rect(surface, (12, 16, 28 + int(pulse)), (x, y, grid_size, grid_size), 1)

        # Resplandor central (Bloom)
        bloom_val = int(math.sin(t*2) * 20) + 35
        draw_alpha(surface, ACCENT, pygame.Rect(W//2-sc(200), H//2-sc(150), sc(400), sc(300)), alpha=bloom_val, r=100)

        # título
        title_txt = 'SNAKE CASE'
        ty = int(H*0.14)
        
        # Efecto de neón multicapa para el título
        f_glow = _font(max(28, SCR.H//9), bold=True)
        for i in range(4, 0, -1):
            alpha = int(35 / i)
            ts_g = f_glow.render(title_txt, True, ACCENT)
            ts_g.set_alpha(alpha)
            surface.blit(ts_g, (W//2-ts_g.get_width()//2, ty - i*sc(2)))

        ts = self.f_title.render(title_txt, True, WHITE)
        surface.blit(ts, (W//2-ts.get_width()//2, ty))

        # subtítulo
        sub = self.f_sub.render(
            'DOS JUGADORES  ·  TRES NIVELES  ·  DINÁMICA PREMIUM', True, ACCENT2)
        surface.blit(sub, (W//2-sub.get_width()//2, ty+ts.get_height()+sc(12)))

        # Línea decorativa
        sep_y = ty + ts.get_height() + sc(42)
        pygame.draw.rect(surface, BORDER_CLR, pygame.Rect(W//2-150, sep_y, 300, 1))

        for b in self.buttons:
            draw_button(surface, b['rect'], b['label'], self.f_btn, b['hover'])

        hint = self.f_sub.render(
            'WASD / FLECHAS  ·  ESC PAUSA  ·  F COMPLETA', True, DIM_TEXT)
        surface.blit(hint, (W//2-hint.get_width()//2, H-sc(28)))


# ── Registro de Jugadores ──────────────────────────────────────────────────
class PlayerSetup:
    _INFO = [
        {'label':'Jugador 1  (WASD)',  'default':'User 1'},
        {'label':'Jugador 2  (↑↓←→)', 'default':'User 2'},
    ]

    def __init__(self):
        self.names  = ['','']
        self.active = 0
        self.mode   = 2 # 1 o 2 jugadores
        self._build()

    def _build(self):
        self.f_title = _font(max(18, SCR.H//18), bold=True)
        self.f_label = _font(max(11, SCR.H//42))
        self.f_input = _font(max(13, SCR.H//34))
        self.f_btn   = _font(max(13, SCR.H//34))
        cx = SCR.W//2
        fw = min(420, int(SCR.W*0.54))
        fh = max(34, int(SCR.H*0.072))
        fy0 = int(SCR.H*0.37)
        gap = int(SCR.H*0.19)
        self._frects = [
            pygame.Rect(cx-fw//2, fy0,     fw, fh),
            pygame.Rect(cx-fw//2, fy0+gap, fw, fh),
        ]
        self._lys = [fy0-sc(22), fy0+gap-sc(22)]
        
        # Selector de modo
        self._mode_rects = [
            pygame.Rect(cx-sc(80), fy0-sc(100), sc(70), sc(30)),
            pygame.Rect(cx+sc(10), fy0-sc(100), sc(70), sc(30))
        ]
        
        rects, _ = _btn_layout(1, 0.28, 0.074, 0.77)
        self._btn = {'rect':rects[0],'label':'▶  JUGAR','action':'play','hover':False}

    def get_names(self):
        n1 = self.names[0].strip() or 'User 1'
        n2 = self.names[1].strip() or 'User 2'
        return n1[:12], n2[:12]

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self._btn['rect'].collidepoint(event.pos): return 'play'
            for i,r in enumerate(self._frects):
                if i==1 and self.mode==1: continue # ignora J2 en modo 1P
                if r.collidepoint(event.pos): self.active=i
            for i,r in enumerate(self._mode_rects):
                if r.collidepoint(event.pos): 
                    self.mode = i+1
                    if self.mode == 1: self.active = 0
        elif event.type == pygame.MOUSEMOTION:
            self._btn['hover']=self._btn['rect'].collidepoint(event.pos)
        elif event.type == pygame.KEYDOWN:
            if   event.key == pygame.K_RETURN:    return 'play'
            elif event.key == pygame.K_TAB:       self.active = 1-self.active
            elif event.key == pygame.K_BACKSPACE: self.names[self.active]=self.names[self.active][:-1]
            elif event.unicode and event.unicode.isprintable():
                if len(self.names[self.active])<12:
                    self.names[self.active]+=event.unicode
        return None

    def draw(self, surface):
        surface.fill(DARK_BG)
        draw_stars(surface)
        W, H = SCR.W, SCR.H
        
        # Título centrado
        t = self.f_title.render('CONFIGURACIÓN DE JUGADORES', True, WHITE)
        ty = int(H*0.10)
        surface.blit(t, (W//2-t.get_width()//2, ty))
        pygame.draw.rect(surface, ACCENT, pygame.Rect(W//2-100, ty+t.get_height()+sc(8), 200, 2))

        # Selector de número de jugadores (Glass Buttons)
        mx, my = W//2 - sc(85), ty + sc(45)
        for i, r in enumerate(self._mode_rects):
            m = i + 1
            act = (self.mode == m)
            # Reposicionar rects para que estén más arriba
            r.y = my
            draw_button(surface, r, f"{m}P", self.f_label, False, 
                        accent=ACCENT if act else BORDER_CLR,
                        idle_bg=(30,40,60) if act else (18,22,34))

        FC = [SNAKE_COLORS[1][0], SNAKE_COLORS[1][1]]
        for i,(rect,ly) in enumerate(zip(self._frects, self._lys)):
            if i==1 and self.mode==1: continue # no dibujar input J2
            active = (i==self.active)
            fc = FC[i]
            info = self._INFO[i]
            
            # Etiqueta
            lbl = self.f_label.render(info['label'].upper(), True, fc)
            surface.blit(lbl, (rect.x + sc(4), ly))
            
            # Panel Input (Glass)
            draw_panel(surface, rect, bg=(20,26,42), border=fc if active else BORDER_CLR, bw=2 if active else 1, r=12)
            
            txt   = self.names[i]
            shown = txt if txt else info['default']
            color = WHITE if txt else DIM_TEXT
            ts    = self.f_input.render(shown, True, color)
            surface.blit(ts, (rect.x+sc(16), rect.centery-ts.get_height()//2))
            
            # Cursor pulsante
            if active and (pygame.time.get_ticks()//400)%2==0:
                cx_ = rect.x+sc(16)+ts.get_width()+sc(2)
                cur_h = ts.get_height()
                pygame.draw.rect(surface, fc, pygame.Rect(cx_, rect.centery-cur_h//2, sc(2), cur_h))

        draw_button(surface, self._btn['rect'], self._btn['label'], self.f_btn, self._btn['hover'])


# ── Menú de Pausa ─────────────────────────────────────────────────────────
class PauseMenu:
    _ITEMS = [
        ('▶  Reanudar',       'resume',  ACCENT),
        ('↺  Reiniciar',      'restart', ACCENT2),
        ('🏠  Menú Principal', 'menu',    DIM_TEXT),
        ('✕  Salir',          'quit',    RED_CLR),
    ]

    def __init__(self): self._build()

    def _build(self):
        self.f_title = _font(max(22, SCR.H//13), bold=True)
        self.f_btn   = _font(max(13, SCR.H//34))
        rects, _ = _btn_layout(4, 0.32, 0.072, 0.44, 0.105)
        self.buttons = [
            {'rect':r,'label':l,'action':a,'accent':ac,'hover':False}
            for r,(l,a,ac) in zip(rects, self._ITEMS)
        ]

    def handle_event(self, event):
        if event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:
            return 'resume'
        if event.type==pygame.MOUSEMOTION:
            for b in self.buttons: b['hover']=b['rect'].collidepoint(event.pos)
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            for b in self.buttons:
                if b['rect'].collidepoint(event.pos): return b['action']
        return None

    def draw(self, surface):
        W,H = SCR.W, SCR.H
        draw_alpha(surface,(6,8,16),pygame.Rect(0,0,W,H),alpha=218)

        # panel central
        pw = min(320, int(W*0.44))
        ph = int(H*0.60)
        panel = pygame.Rect(W//2-pw//2, H//2-ph//2-sc(20), pw, ph)
        draw_panel(surface, panel, bg=(14,18,32), border=ACCENT, bw=2, r=8)

        ty = panel.y+sc(18)
        t  = self.f_title.render('PAUSA', True, ACCENT)
        surface.blit(t, (W//2-t.get_width()//2, ty))
        pygame.draw.rect(surface, ACCENT,
                         pygame.Rect(W//2-45, ty+t.get_height()+sc(4), 90, sc(2)))

        for b in self.buttons:
            draw_button(surface, b['rect'], b['label'], self.f_btn,
                        b['hover'], accent=b['accent'])


# ── Game Over ──────────────────────────────────────────────────────────────
class GameOverScreen:
    _WIN_MSGS  = ['¡MAESTRO DE LAS SERPIENTES!','¡DOMINIO TOTAL DEL MAPA!','¡TRES NIVELES, CERO EXCUSAS!']
    _LOSE_MSGS = ['...y así termina tu leyenda. Por ahora.','Las serpientes mueren, la venganza vive.','La próxima será diferente. O no.']

    def __init__(self):
        self.victory = False
        self.results = []
        self.msg     = ''
        self.buttons = []
        self._build()

    def _build(self):
        self.f_big   = _font(max(22, SCR.H//11), bold=True)
        self.f_msg   = _font(max(11, SCR.H//42))
        self.f_label = _font(max(12, SCR.H//36), bold=True)
        self.f_val   = _font(max(12, SCR.H//36))
        self.f_btn   = _font(max(13, SCR.H//34))
        bw = max(150, int(SCR.W*0.24))
        bh = max(34,  int(SCR.H*0.072))
        by = int(SCR.H*0.84)
        cx = SCR.W//2
        self.buttons = [
            {'rect':pygame.Rect(cx-bw-sc(14),by,bw,bh),'label':'↺  Reintentar','action':'retry','hover':False},
            {'rect':pygame.Rect(cx+sc(14),    by,bw,bh),'label':'🏠  Menú',      'action':'menu', 'hover':False},
        ]

    def set_results(self, victory, p1, p2, level):
        self.victory = victory
        self.results = [
            {'name':p1.name,'score':p1.score,'level':level,'alive':p1.alive,'color':p1.color}
        ]
        if p2:
            self.results.append(
                {'name':p2.name,'score':p2.score,'level':level,'alive':p2.alive,'color':p2.color}
            )
        self.msg = random.choice(self._WIN_MSGS if victory else self._LOSE_MSGS)
        self._build()

    def handle_event(self, event):
        if event.type==pygame.MOUSEMOTION:
            for b in self.buttons: b['hover']=b['rect'].collidepoint(event.pos)
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            for b in self.buttons:
                if b['rect'].collidepoint(event.pos): return b['action']
        elif event.type==pygame.KEYDOWN and event.key==pygame.K_RETURN:
            return 'retry'
        return None

    def draw(self, surface):
        W,H = SCR.W, SCR.H
        surface.fill(DARK_BG)
        draw_stars(surface)
        t_sec = pygame.time.get_ticks() / 1000.0

        tc  = GOLD if self.victory else RED_CLR
        txt = '¡MISIÓN CUMPLIDA!' if self.victory else 'GAME OVER'
        
        # Título con resplandor pulsante
        pulse = 0.8 + math.sin(t_sec * 5) * 0.2
        ts  = self.f_big.render(txt, True, tc)
        ty  = int(H*0.07)
        glow_rect = ts.get_rect(center=(W//2, ty + ts.get_height()//2))
        # Halo de fondo
        draw_neon_circle(surface, tc, glow_rect.center, ts.get_width()//2 + sc(10), glow_layers=3)
        surface.blit(ts, (W//2-ts.get_width()//2, ty))

        ms = self.f_msg.render(self.msg.upper(), True, DIM_TEXT)
        surface.blit(ms, (W//2-ms.get_width()//2, ty+ts.get_height()+sc(8)))

        sep = ty+ts.get_height()+sc(40)
        
        # Tabla de Resultados (Glass)
        tw  = min(680, int(W*0.90))
        tx0 = W//2-tw//2
        draw_panel(surface, pygame.Rect(tx0, sep, tw, sc(30)), bg=(30,10,10) if not self.victory else (10,30,10), border=tc, bw=1, r=4)
        
        CX  = [tx0+int(tw*.08), tx0+int(tw*.35), tx0+int(tw*.65), tx0+int(tw*.88)]
        for h,hx in zip(['#','JUGADOR','PUNTOS','NIV'], CX):
            hs = self.f_label.render(h, True, WHITE)
            surface.blit(hs, (hx, sep + sc(6)))

        rh = max(54, int(H*0.12))
        for i,r in enumerate(self.results):
            ry  = sep+sc(36)+i*(rh+sc(8))
            bg  = (28,34,54) if i%2==0 else (22,28,46)
            row_rect = pygame.Rect(tx0, ry, tw, rh)
            # Fila Glass con borde del color del jugador
            draw_panel(surface, row_rect, bg=bg, border=r['color'], bw=2 if r['alive'] else 1, r=8)

            for val,hx,fc in [
                (str(i+1), CX[0], r['color']),
                (r['name'], CX[1], WHITE),
                (f"{r['score']:,}", CX[2], GOLD),
                (str(r['level']), CX[3], ACCENT2),
            ]:
                s = self.f_val.render(val, True, fc)
                surface.blit(s, (hx, ry+rh//2-s.get_height()//2))

            # Estado (Viva/Muerta)
            st_color = ACCENT if r['alive'] else RED_CLR
            st_text  = '✓ EN PIE' if r['alive'] else '✗ CAÍDA'
            st_surf  = self.f_msg.render(st_text, True, st_color)
            surface.blit(st_surf, (tx0 + sc(12), ry + rh - sc(18)))

        for b in self.buttons:
            draw_button(surface, b['rect'], b['label'], self.f_btn, b['hover'])


# ── Ranking ────────────────────────────────────────────────────────────────
class RankingScreen:
    def __init__(self): self._build()

    def _build(self):
        self.f_title = _font(max(20, SCR.H//15), bold=True)
        self.f_head  = _font(max(11, SCR.H//40), bold=True)
        self.f_row   = _font(max(11, SCR.H//40))
        self.f_btn   = _font(max(13, SCR.H//34))
        rects, _ = _btn_layout(1, 0.26, 0.072, 0.88)
        self._btn = {'rect':rects[0],'label':'← Volver','action':'menu','hover':False}

    def handle_event(self, event):
        if event.type==pygame.MOUSEMOTION:
            self._btn['hover']=self._btn['rect'].collidepoint(event.pos)
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            if self._btn['rect'].collidepoint(event.pos): return 'menu'
        elif event.type==pygame.KEYDOWN and event.key in (pygame.K_ESCAPE,pygame.K_RETURN):
            return 'menu'
        return None

    def draw(self, surface, ranking):
        W,H = SCR.W, SCR.H
        surface.fill(DARK_BG)
        draw_stars(surface)

        ty = int(H*0.06)
        t  = self.f_title.render('RANKING GLOBAL', True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, ty))
        pygame.draw.rect(surface, GOLD, pygame.Rect(W//2-80, ty+t.get_height()+sc(6), 160, 2))

        tw  = min(700, int(W*0.92))
        tx0 = W//2-tw//2
        CX  = [tx0+int(tw*.08), tx0+int(tw*.26), tx0+int(tw*.66), tx0+int(tw*.88)]
        hy  = ty+t.get_height()+sc(24)
        
        # Cabecera
        for h,hx in zip(['#','JUGADOR','PUNTOS','NIV'], CX):
            hs = self.f_head.render(h, True, DIM_TEXT)
            surface.blit(hs, (hx, hy))
        pygame.draw.rect(surface, BORDER_CLR, pygame.Rect(tx0, hy+sc(22), tw, 1))

        rh = max(28, int((H*0.65)/10))
        for i,e in enumerate(ranking[:10]):
            ry  = hy+sc(30)+i*(rh+sc(4))
            bg  = (26,34,52) if i%2==0 else (20,26,44)
            row_rect = pygame.Rect(tx0, ry, tw, rh)
            # Filas estilo Glass
            draw_panel(surface, row_rect, bg=bg, border=(40,50,70), bw=1, r=6)
            
            # Colores de medalla
            medal_colors = {0:GOLD, 1:(200,200,200), 2:(180,110,50)}
            fc_rank = medal_colors.get(i, DIM_TEXT)
            
            for val,hx,fc in [
                (str(i+1), CX[0], fc_rank),
                (e.get('name','PLAYER'), CX[1], WHITE),
                (f"{e.get('score',0):,}", CX[2], GOLD),
                (str(e.get('level',1)), CX[3], ACCENT2),
            ]:
                s = self.f_row.render(val, True, fc)
                surface.blit(s, (hx, ry+rh//2-s.get_height()//2))

        draw_button(surface, self._btn['rect'], self._btn['label'], self.f_btn, self._btn['hover'])


# ── Tutorial ───────────────────────────────────────────────────────────────
class TutorialScreen:
    def __init__(self):
        self.page = 0
        self._build()

    def _build(self):
        self.f_title = _font(max(20, SCR.H//16), bold=True)
        self.f_text  = _font(max(12, SCR.H//36))
        self.f_btn   = _font(max(13, SCR.H//34))
        
        bw = max(140, int(SCR.W*0.22))
        bh = max(34,  int(SCR.H*0.07))
        by = int(SCR.H * 0.88)
        self.btn_prev = {'rect': pygame.Rect(SCR.W//2-bw-sc(10), by, bw, bh), 'label': '← Anterior', 'hover': False}
        self.btn_next = {'rect': pygame.Rect(SCR.W//2+sc(10), by, bw, bh), 'label': 'Siguiente →', 'hover': False}
        self.btn_exit = {'rect': pygame.Rect(SCR.W-bw-sc(20), sc(20), bw, bh), 'label': '✕ Cerrar', 'hover': False}

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            self.btn_prev['hover'] = self.btn_prev['rect'].collidepoint(event.pos)
            self.btn_next['hover'] = self.btn_next['rect'].collidepoint(event.pos)
            self.btn_exit['hover'] = self.btn_exit['rect'].collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.btn_prev['rect'].collidepoint(event.pos) and self.page > 0:
                self.page -= 1
            elif self.btn_next['rect'].collidepoint(event.pos) and self.page < 3:
                self.page += 1
            elif self.btn_exit['rect'].collidepoint(event.pos):
                return 'menu'
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE: return 'menu'
            if event.key == pygame.K_LEFT and self.page > 0: self.page -= 1
            if event.key == pygame.K_RIGHT and self.page < 3: self.page += 1
        return None

    def draw(self, surface):
        surface.fill(DARK_BG)
        draw_stars(surface)
        W, H = SCR.W, SCR.H
        
        # Título
        title_str = ["CONTROLES", "MANZANAS", "REGLAS", "EVENTOS"][self.page]
        t = self.f_title.render(f"TUTORIAL: {title_str} ({self.page+1}/4)", True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, sc(30)))

        # Contenido por página
        if self.page == 0:
            self._draw_page0(surface)
        elif self.page == 1:
            self._draw_page1(surface)
        elif self.page == 2:
            self._draw_page2(surface)
        else:
            self._draw_page3(surface)

        # Botones
        if self.page > 0:
            draw_button(surface, self.btn_prev['rect'], self.btn_prev['label'], self.f_btn, self.btn_prev['hover'])
        if self.page < 3:
            draw_button(surface, self.btn_next['rect'], self.btn_next['label'], self.f_btn, self.btn_next['hover'])
        draw_button(surface, self.btn_exit['rect'], self.btn_exit['label'], self.f_btn, self.btn_exit['hover'], accent=RED_CLR)

    def _draw_page0(self, s):
        lines = [
            "Jugador 1: Usa las teclas W, A, S, D para moverte.",
            "Jugador 2: Usa las FLECHAS del teclado.",
            "",
            "Pausa: Presiona ESC durante la partida.",
            "Pantalla Completa: Presiona F en cualquier momento."
        ]
        curr_y = sc(120)
        for line in lines:
            txt = self.f_text.render(line, True, WHITE)
            s.blit(txt, (SCR.W//2-txt.get_width()//2, curr_y))
            curr_y += sc(35)

    def _draw_page1(self, s):
        apples = [
            (NormalApple((0,0)), "Normal: Te hace crecer y da 50 pts."),
            (SlowApple((0,0)),   "Azul: Ralentiza tu velocidad por 5s."),
            (ShrinkApple((0,0)), "Morada: Reduce tu tamaño en 3 segmentos."),
            (LifeApple((0,0)),   "Dorada: Te otorga una vida extra (Máx 3).")
        ]
        curr_y = sc(120)
        for app, desc in apples:
            # Dibujar preview de manzana manualmente
            cx, cy = SCR.W//2 - sc(180), curr_y + sc(10)
            draw_neon_circle(s, app.color, (cx, cy), sc(10), glow_layers=3)
            txt = self.f_text.render(desc, True, WHITE)
            s.blit(txt, (cx + sc(30), curr_y))
            curr_y += sc(50)

    def _draw_page2(self, s):
        lines = [
            "1. No choques contra las paredes ni los obstáculos.",
            "2. No choques contra tu propio cuerpo ni el del oponente.",
            "3. En modo 2 Jugadores, si uno muere, el otro gana inmediatamente.",
            "4. Completa el tiempo de cada nivel para avanzar.",
            "5. ¡En el Nivel 3 los obstáculos se mueven! Ten cuidado."
        ]
        curr_y = sc(120)
        for line in lines:
            txt = self.f_text.render(line, True, WHITE)
            s.blit(txt, (SCR.W//2-txt.get_width()//2, curr_y))
            curr_y += sc(40)

    def _draw_page3(self, s):
        lines = [
            "Portales: Cian/Magenta. Teletransportan y cambian de lugar.",
            "Hielo (Azul claro): Aumenta velocidad considerablemente.",
            "Barro (Marrón): Ralentiza tu movimiento.",
            "",
            "Combo X2: Come 3 frutas en 5 segundos para duplicar puntos.",
            "Alerta Roja: El fondo parpadea cuando quedan < 10 segundos."
        ]
        curr_y = sc(110)
        for i, line in enumerate(lines):
            color = WHITE
            if "Portales" in line: color = (0, 255, 255)
            if "Hielo" in line: color = (180, 220, 255)
            if "Barro" in line: color = (139, 69, 19)
            if "Combo" in line: color = GOLD
            if "Alerta" in line: color = (255, 50, 50)
            
            txt = self.f_text.render(line, True, color)
            s.blit(txt, (SCR.W//2-txt.get_width()//2, curr_y))
            curr_y += sc(45)


# ── Transición de nivel ────────────────────────────────────────────────────
class WinLevelScreen:
    def __init__(self):
        self._build()

    def _build(self):
        self.f_big   = _font(max(22, SCR.H//10), bold=True)
        self.f_sub   = _font(max(12, SCR.H//34))
        self.f_btn   = _font(max(13, SCR.H//34))
        
        bw = max(160, int(SCR.W*0.26))
        bh = max(34,  int(SCR.H*0.072))
        by = int(SCR.H*0.62)
        cx = SCR.W//2
        self.buttons = [
            {'rect': pygame.Rect(cx-bw-sc(12), by, bw, bh), 'label': '▶ Siguiente', 'action': 'next', 'hover': False},
            {'rect': pygame.Rect(cx+sc(12),    by, bw, bh), 'label': '🏠 Menú',      'action': 'menu', 'hover': False},
        ]

    def handle_event(self, event):
        if event.type == pygame.MOUSEMOTION:
            for b in self.buttons: b['hover'] = b['rect'].collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for b in self.buttons:
                if b['rect'].collidepoint(event.pos): return b['action']
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            return 'next'
        return None

    def draw(self, surface, level):
        W, H = SCR.W, SCR.H
        # Fondo oscurecido con efecto de desenfoque visual (overlay)
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (4, 6, 14, 220), (0,0,W,H))
        surface.blit(overlay, (0,0))
        
        # Panel central Glass
        panel_w, panel_h = sc(480), sc(240)
        panel_rect = pygame.Rect(W//2-panel_w//2, H//2-panel_h//2 - sc(20), panel_w, panel_h)
        draw_panel(surface, panel_rect, bg=(14,24,40), border=GOLD, bw=2, r=16)

        t = self.f_big.render(f'¡NIVEL {level} COMPLETADO!', True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, H//2-sc(90)))

        # Limpiar partículas al ganar nivel
        GameManager().particle_system.clear()
        
        sub = self.f_sub.render('¿ESTÁS LISTO PARA EL SIGUIENTE DESAFÍO?', True, WHITE)
        surface.blit(sub, (W//2-sub.get_width()//2, H//2-sc(20)))

        for b in self.buttons:
            draw_button(surface, b['rect'], b['label'], self.f_btn, b['hover'], accent=GOLD)


# ── Victoria total ─────────────────────────────────────────────────────────
class WinGameScreen:
    def __init__(self): self._build()

    def _build(self):
        self.f_big = _font(max(26, SCR.H//9),  bold=True)
        self.f_sub = _font(max(13, SCR.H//32))
        self.f_btn = _font(max(13, SCR.H//34))
        rects, _ = _btn_layout(1, 0.30, 0.074, 0.72)
        self._btn = {'rect':rects[0],'label':'🏠  Menú Principal','action':'menu','hover':False}

    def handle_event(self, event):
        if event.type==pygame.MOUSEMOTION:
            self._btn['hover']=self._btn['rect'].collidepoint(event.pos)
        elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
            if self._btn['rect'].collidepoint(event.pos): return 'menu'
        elif event.type==pygame.KEYDOWN and event.key==pygame.K_RETURN:
            return 'menu'
        return None

    def draw(self, surface):
        W,H = SCR.W, SCR.H
        surface.fill(DARK_BG)
        draw_stars(surface)
        t_sec = pygame.time.get_ticks()/1000.0

        # Partículas de confeti neón cayendo
        if random.random() < 0.2:
            colors = [GOLD, CYAN_CLR, MAGENTA_CLR, WHITE]
            GameManager().particle_system.emit((random.randint(0, W), 0), random.choice(colors), count=1, speed=2, life=4)
        GameManager().particle_system.update(1/60)
        GameManager().particle_system.draw(surface)

        # Órbita de partículas doradas (Anillo de gloria)
        for i in range(40):
            a   = (i/40)*2*math.pi + t_sec*1.2
            rx  = int(W//2 + math.cos(a) * sc(280))
            ry  = int(H//2 + math.sin(a) * sc(200))
            r   = max(2, int(4 + math.sin(a*4 + t_sec*2)*2))
            pygame.draw.circle(surface, GOLD, (rx,ry), r)
            # Brillo orbital
            if i % 8 == 0:
                draw_neon_circle(surface, WHITE, (rx, ry), r-1, glow_layers=2)

        # Título VICTORIA SUPREMA
        t = self.f_big.render('¡VICTORIA SUPREMA!', True, WHITE)
        draw_neon_circle(surface, GOLD, (W//2, int(H*0.25)), t.get_width()//2 + sc(20), glow_layers=4)
        surface.blit(t, (W//2-t.get_width()//2, int(H*0.20)))

        # Panel de Logros (Glass)
        panel_w, panel_h = sc(500), sc(180)
        panel_rect = pygame.Rect(W//2-panel_w//2, H//2-sc(40), panel_w, panel_h)
        draw_panel(surface, panel_rect, bg=(10,20,40), border=GOLD, bw=2, r=12)

        msgs = [
            'HAS COMPLETADO TODOS LOS DESAFÍOS',
            'TE HAS CONVERTIDO EN UNA LEYENDA DIGITAL',
            'PUNTUACIÓN MÁXIMA ALCANZADA'
        ]
        for i, msg in enumerate(msgs):
            s = self.f_sub.render(msg, True, ACCENT if i==0 else WHITE)
            surface.blit(s, (W//2-s.get_width()//2, panel_rect.y + sc(30) + i*sc(35)))

        draw_button(surface, self._btn['rect'], self._btn['label'], self.f_btn, self._btn['hover'])


# ═══════════════════════════════════════════════════════════════════════════
# LEVEL MANAGER
# ═══════════════════════════════════════════════════════════════════════════
class LevelManager:
    def __init__(self):
        self.current_level = 1
        self.timer: float  = float(TIME_PER_LEVEL[1])
        self.game_map      = Level1Map()

    def load_level(self, n):
        self.current_level = n
        self.timer = float(TIME_PER_LEVEL.get(n, 60))
        self.game_map = {1:Level1Map,2:Level2Map,3:Level3Map}.get(n,Level1Map)()

    def update(self, dt):
        self.timer = max(0.0, self.timer-dt)

    def is_complete(self): return self.timer <= 0.0
    def next_level(self):
        nxt = self.current_level+1
        if nxt>3: return False
        self.load_level(nxt); return True

    def get_multiplier(self): return SCORE_MULT.get(self.current_level, 1.0)


# ═══════════════════════════════════════════════════════════════════════════
# GAME MANAGER  (Singleton – FSM)
# ═══════════════════════════════════════════════════════════════════════════
class GameManager:
    _instance = None
    def __new__(cls):
        if not cls._instance: cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if getattr(self,'_ready',False): return
        self._ready = True
        pygame.init()
        pygame.mixer.init(44100, -16, 1)
        pygame.mixer.set_num_channels(16)
        _init_stars()
        self.screen = pygame.display.set_mode((800,600), pygame.RESIZABLE)
        pygame.display.set_caption('🐍  Snake Case')
        SCR.apply(800,600)
        self.clock   = pygame.time.Clock()
        self.state   = 'MENU'
        self.running = True
        self._scores_saved = False
        
        # Efectos visuales
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.flash_timer = 0.0
        self.particle_system = ParticleSystem()
        self.transitions = TransitionManager()
        self.impact_timer = 0.0

        self.level_manager  = LevelManager()
        self.score_manager  = ScoreManager()
        self.sound_manager  = SoundManager()
        self.apple_spawner  = AppleSpawner()
        self.players: list  = []
        self._ending        = False # Flag para evitar múltiples triggers de fin de juego

        self._build_screens()

    # ── pantallas ──────────────────────────────────────────────────────────
    def _build_screens(self):
        self.hud              = HUD()
        self.menu_screen      = MenuScreen()
        self.player_setup     = PlayerSetup()
        self.pause_menu       = PauseMenu()
        self.game_over_screen = GameOverScreen()
        self.ranking_screen   = RankingScreen()
        self.win_level_screen = WinLevelScreen()
        self.win_game_screen  = WinGameScreen()
        self.tutorial_screen  = TutorialScreen()
        self.game_mode        = 2 # default
        self.particle_system.clear()

    def _rebuild_after_resize(self):
        """Reconstruye todo lo dependiente de resolución."""
        self._build_screens()
        self.level_manager.game_map.bake()
        if self.players:
            lv = self.level_manager.current_level
            for p in self.players: p.set_level(lv)

    # ── pantalla completa ──────────────────────────────────────────────────
    def _toggle_fullscreen(self):
        if SCR.FS:
            # volver a ventana 800×600
            SCR.FS = False
            self.screen = pygame.display.set_mode((800,600), pygame.RESIZABLE)
            SCR.apply(800,600)
        else:
            SCR.FS = True
            info = pygame.display.Info()
            self.screen = pygame.display.set_mode(
                (info.current_w, info.current_h), pygame.FULLSCREEN)
            SCR.apply(info.current_w, info.current_h)
        pygame.display.set_caption('🐍  Snake Case')
        self._rebuild_after_resize()

    def trigger_shake(self, intensity, duration):
        self.shake_timer = duration
        self.shake_intensity = intensity

    def trigger_flash(self, duration=0.15):
        self.flash_timer = duration

    def trigger_impact(self, duration=0.12):
        self.impact_timer = duration

    # ── estado ─────────────────────────────────────────────────────────────
    def change_state(self, new_state, immediate=False):
        if immediate:
            self._do_change_state(new_state)
        else:
            self.transitions.fade_to(callback=lambda: self._do_change_state(new_state))

    def _do_change_state(self, new_state):
        if new_state == 'PLAYING':
            self.sound_manager.play_music(self.level_manager.current_level)
        elif new_state == 'MENU':
            self.sound_manager.stop_music()
        self.state = new_state

    # ── juego ──────────────────────────────────────────────────────────────
    def reset_game(self, from_level=1, keep_scores=False):
        self.level_manager.load_level(from_level)
        self.apple_spawner.clear()
        self._scores_saved = False
        self._ending = False
        self.game_mode = self.player_setup.mode
        n1,n2 = self.player_setup.get_names()
        s1 = self.players[0].score if keep_scores and self.players else 0
        s2 = self.players[1].score if keep_scores and self.players and len(self.players)>1 else 0
        
        self.players = [Snake(0,n1,(5,12),from_level)]
        if self.game_mode == 2:
            self.players.append(Snake(1,n2,(24,12),from_level))
            
        self.players[0].score=s1
        if len(self.players)>1: self.players[1].score=s2

    def update_game(self, dt):
        map_objs = self.level_manager.game_map
        for s in self.players:
            if s.alive:
                # Detección de TERRENO
                head = s.body[0]
                s.terrain_mult = 1.0
                for z in map_objs.zones:
                    zc, zr, zw, zh = z['rect']
                    if zc <= head[0] < zc+zw and zr <= head[1] < zr+zh:
                        s.terrain_mult = 0.7 if z['type'] == 'ICE' else 1.5
                        break
                s.update(dt, self.particle_system)

        for s in self.players:
            if s.alive:
                if len(self.players) > 1:
                    target_other = next(p for p in self.players if p != s)
                else:
                    target_other = Snake(-1, "", (0, 0))
                    target_other.alive = False
                    target_other.body = []
                
                prev_lives = s.lives
                CollisionManager.check_all(s, target_other,
                    self.level_manager.game_map, self.apple_spawner.apples,
                    self.particle_system, self.sound_manager, 
                    self.trigger_shake, self.trigger_flash)
                
                if s.lives < prev_lives:
                    self.trigger_shake(12, 0.3)
                    self.trigger_flash(0.12)
        self.level_manager.game_map.update(dt)
        self.apple_spawner.update(dt, self.level_manager.game_map, self.players)
        self.level_manager.update(dt)
        self._check_end()

    def _check_end(self):
        if self.state != 'PLAYING': return
        
        # En modo 1P termina si muere. En modo 2P termina si CUALQUIERA muere (competitivo).
        someone_died = any(not p.alive for p in self.players)
        
        if someone_died:
            self._end_game(False); return
            
        if self.level_manager.is_complete():
            if self.level_manager.current_level >= 3:
                self._end_game(True)
            else:
                self.change_state('WIN_LEVEL')

    def _apply_time_bonus(self):
        # Solo dar bono si se completó el nivel con éxito
        if self.level_manager.timer <= 0.1: # Margen para considerar nivel completado
            elapsed = TIME_PER_LEVEL[self.level_manager.current_level] - self.level_manager.timer
            for p in self.players: p.score += int(elapsed*10)

    def _save_scores(self):
        if self._scores_saved: return
        self._scores_saved = True
        mult = self.level_manager.get_multiplier()
        for p in self.players:
            self.score_manager.add_score(p.name, int(p.score*mult),
                                         self.level_manager.current_level)

    def _end_game(self, victory):
        if self._ending: return # Evitar llamadas múltiples durante transición
        self._ending = True
        
        if victory:
            self._apply_time_bonus()
        
        self._save_scores()
        p2 = self.players[1] if len(self.players)>1 else None
        self.game_over_screen.set_results(
            victory, self.players[0], p2,
            self.level_manager.current_level)
        self.change_state('WIN_GAME' if victory else 'GAMEOVER')



    # ── eventos ────────────────────────────────────────────────────────────
    def handle_events(self, dt=0.0):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False; return

            # Redimensionado de ventana (modo RESIZABLE)
            if event.type == pygame.VIDEORESIZE and not SCR.FS:
                w = max(400, event.w);  h = max(300, event.h)
                self.screen = pygame.display.set_mode((w,h), pygame.RESIZABLE)
                SCR.apply(w, h)
                self._rebuild_after_resize()
                continue

            # F = toggle pantalla completa
            if event.type == pygame.KEYDOWN and event.key == pygame.K_f:
                self._toggle_fullscreen(); continue

            # Escape en pantalla completa también sale de ella
            if (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE
                    and SCR.FS and self.state == 'MENU'):
                self._toggle_fullscreen(); continue

            if self.state == 'MENU':
                act = self.menu_screen.handle_event(event, dt)
                if   act=='start':   self.change_state('PLAYER_SETUP')
                elif act=='tutorial': self.change_state('TUTORIAL')
                elif act=='ranking': self.change_state('RANKING')
                elif act=='quit':    self.running=False

            elif self.state == 'PLAYER_SETUP':
                act = self.player_setup.handle_event(event)
                if act=='play':
                    self.reset_game(1); self.change_state('PLAYING')

            elif self.state == 'PLAYING':
                if event.type == pygame.KEYDOWN:
                    k = event.key
                    if   k==pygame.K_ESCAPE: self.change_state('PAUSED', immediate=True)
                    elif k==pygame.K_w:      self.players[0].set_direction('UP')
                    elif k==pygame.K_s:      self.players[0].set_direction('DOWN')
                    elif k==pygame.K_a:      self.players[0].set_direction('LEFT')
                    elif k==pygame.K_d:      self.players[0].set_direction('RIGHT')
                    if len(self.players) > 1:
                        if   k==pygame.K_UP:     self.players[1].set_direction('UP')
                        elif k==pygame.K_DOWN:   self.players[1].set_direction('DOWN')
                        elif k==pygame.K_LEFT:   self.players[1].set_direction('LEFT')
                        elif k==pygame.K_RIGHT:  self.players[1].set_direction('RIGHT')

            elif self.state == 'PAUSED':
                act = self.pause_menu.handle_event(event)
                if   act=='resume':  self.change_state('PLAYING')
                elif act=='restart':
                    self.reset_game(self.level_manager.current_level)
                    self.change_state('PLAYING')
                elif act=='menu':    self.change_state('MENU')
                elif act=='quit':    self.running=False

            elif self.state == 'GAMEOVER':
                act = self.game_over_screen.handle_event(event)
                if   act=='retry':
                    self.reset_game(1); self.change_state('PLAYING')
                elif act=='menu':    self.change_state('MENU')

            elif self.state == 'RANKING':
                act = self.ranking_screen.handle_event(event)
                if act=='menu':      self.change_state('MENU')

            elif self.state == 'TUTORIAL':
                act = self.tutorial_screen.handle_event(event)
                if act=='menu':      self.change_state('MENU')

            elif self.state == 'WIN_LEVEL':
                act = self.win_level_screen.handle_event(event)
                if act == 'next':
                    self._proceed_to_next_level()
                elif act == 'menu':
                    self.change_state('MENU')

            elif self.state == 'WIN_GAME':
                act = self.win_game_screen.handle_event(event)
                if act=='menu':      self.change_state('MENU')

    def _proceed_to_next_level(self):
        n1,n2 = self.players[0].name, (self.players[1].name if len(self.players)>1 else "User 2")
        s1,s2 = self.players[0].score, (self.players[1].score if len(self.players)>1 else 0)
        if self.level_manager.next_level():
            self.apple_spawner.clear()
            self._scores_saved = False
            lv = self.level_manager.current_level
            self.players = [Snake(0,n1,(5,12),lv)]
            if self.game_mode == 2:
                self.players.append(Snake(1,n2,(24,12),lv))
            self.players[0].score=s1
            if len(self.players)>1: self.players[1].score=s2
            self.change_state('PLAYING')
        else:
            self._apply_time_bonus(); self._save_scores()
            self.change_state('WIN_GAME')

    # ── update ─────────────────────────────────────────────────────────────
    def update(self, dt):
        # Actualizar transiciones (siempre corren, incluso en pausa/impacto)
        self.transitions.update(dt)

        # Congelar lógica si hay un Impact Frame
        if self.impact_timer > 0:
            self.impact_timer = max(0.0, self.impact_timer - dt)
            return
        
        # Actualizar efectos globales siempre
        if self.shake_timer > 0: self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.flash_timer > 0: self.flash_timer = max(0.0, self.flash_timer - dt)
        self.particle_system.update(dt)

        if self.state == 'PLAYING':
            self.update_game(dt)

    # ── draw ───────────────────────────────────────────────────────────────
    def draw(self):
        s = self.state
        time_left = self.level_manager.timer
        panic = 1.0 - (time_left / 10.0) if time_left < 10 else 0.0
        
        # Calcular offset de Screen Shake
        off_x, off_y = 0, 0
        if self.shake_timer > 0:
            off_x = random.randint(-int(self.shake_intensity), int(self.shake_intensity))
            off_y = random.randint(-int(self.shake_intensity), int(self.shake_intensity))

        # En estados de juego, aplicamos el Shake y dibujamos partículas
        if s in ('PLAYING', 'PAUSED', 'WIN_LEVEL'):
            # Dibujamos en una superficie intermedia si hay shake
            if off_x != 0 or off_y != 0:
                temp = pygame.Surface((SCR.W, SCR.H))
                temp.fill(DARK_BG)
                draw_stars(temp, panic=panic) # Estrellas de fondo en el juego
                self._draw_game(temp)
                self.particle_system.draw(temp)
                self.screen.blit(temp, (off_x, off_y))
            else:
                draw_stars(self.screen, panic=panic)
                self._draw_game(self.screen)
                self.particle_system.draw(self.screen)
            
            if s == 'PAUSED':    self.pause_menu.draw(self.screen)
            if s == 'WIN_LEVEL': self.win_level_screen.draw(self.screen, self.level_manager.current_level)
        
        elif s == 'MENU':         self.menu_screen.draw(self.screen)
        elif s == 'PLAYER_SETUP': self.player_setup.draw(self.screen)
        elif s == 'GAMEOVER':     self.game_over_screen.draw(self.screen)
        elif s == 'WIN_GAME':     self.win_game_screen.draw(self.screen)
        elif s == 'RANKING':      self.ranking_screen.draw(self.screen, self.score_manager.get_ranking())
        elif s == 'TUTORIAL':     self.tutorial_screen.draw(self.screen)

        # Transiciones
        self.transitions.draw(self.screen)

        # Efecto Flash de Colisión (Blanco sobre todo)
        if self.flash_timer > 0:
            alpha = int((self.flash_timer / 0.12) * 230)
            draw_alpha(self.screen, (255, 255, 255), self.screen.get_rect(), alpha=max(0, min(255, alpha)))

        pygame.display.flip()

    def _draw_game(self, surf):
        self.level_manager.game_map.draw(surf, self.level_manager.timer)
        self.apple_spawner.draw(surf)
        for s in self.players: s.draw(surf)
        p2 = self.players[1] if len(self.players)>1 else None
        self.hud.draw(surf,
                      self.players[0], p2,
                      self.level_manager.timer,
                      self.level_manager.current_level)
    def run(self):
        while self.running:
            dt = self.clock.tick(FPS)/1000.0
            self.handle_events(dt)
            if not self.running: break
            self.update(dt)
            self.draw()
        self.sound_manager.stop_music()


# ═══════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════
def main():
    pygame.init()
    pygame.mixer.init()
    game = GameManager()
    game.run()
    pygame.quit()
    sys.exit()

if __name__ == '__main__':
    main()
