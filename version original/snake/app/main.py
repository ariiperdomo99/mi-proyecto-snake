# ═══════════════════════════════════════════════════════════════════════════
# IMPORTS
# ═══════════════════════════════════════════════════════════════════════════
import pygame
import json
import random
import os
import sys
import math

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


def draw_alpha(surface, color, rect, alpha=180):
    s = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
    s.fill((*color[:3], alpha))
    surface.blit(s, (rect.x, rect.y))


def draw_panel(surface, rect, bg=PANEL_BG, border=BORDER_CLR, bw=1, r=6):
    pygame.draw.rect(surface, bg,     rect, border_radius=r)
    pygame.draw.rect(surface, border, rect, bw, border_radius=r)


def draw_button(surface, rect, label, font, hover,
                accent=ACCENT, idle_bg=PANEL_BG2, text_color=WHITE):
    sh = pygame.Rect(rect.x+3, rect.y+4, rect.w, rect.h)
    pygame.draw.rect(surface, (5,6,12), sh, border_radius=6)
    bg = tuple(min(255,c+22) for c in idle_bg) if hover else idle_bg
    pygame.draw.rect(surface, bg,                        rect, border_radius=6)
    pygame.draw.rect(surface, accent if hover else BORDER_CLR,
                     rect, 2 if hover else 1, border_radius=6)
    if hover:
        bar = pygame.Rect(rect.x+1, rect.y+8, sc(3), rect.h-16)
        pygame.draw.rect(surface, accent, bar, border_radius=2)
        draw_alpha(surface, accent,
                   pygame.Rect(rect.x+4, rect.y+1, rect.w-8, rect.h-2), alpha=20)
    t = font.render(label, True, text_color)
    surface.blit(t, (rect.centerx - t.get_width()//2,
                     rect.centery - t.get_height()//2))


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

def draw_stars(surface):
    for sx, sy, sr, sa in _STAR_SEED:
        x = sx % SCR.W;  y = sy % SCR.H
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
        r  = max(3, int(cs//2 - 2 + math.sin(self._pulse) * sc(2)))

        # halo neon
        draw_neon_circle(surface, self.color, (cx, cy), r, glow_layers=3)

        # brillo
        hi = tuple(min(255,c+100) for c in self.color)
        pygame.draw.circle(surface, hi, (cx - r//3, cy - r//3), max(2, r//4))

        # borde oscuro
        dk = tuple(max(0,c-80) for c in self.color)
        pygame.draw.circle(surface, dk, (cx, cy), r, 1)

        # ícono
        self._icon(surface, cx, cy, r)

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
        self._bg       = None
        self._load_obstacles()
        self.bake()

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
        return [(c,r) for c in range(1,COLS-1) for r in range(1,ROWS-1)
                if self.grid[c][r]=='E' and (c,r) not in occ]

    def draw(self, surface):
        surface.blit(self._bg, (0,0))
        cs = SCR.CS
        for c,r in self.obstacles:
            rect = pygame.Rect(c*cs+SCR.OX, r*cs+SCR.HH, cs, cs)
            pygame.draw.rect(surface, self.OBS_CLR,  rect)
            pygame.draw.rect(surface, self.OBS_IN,   rect.inflate(-sc(4),-sc(4)))
            pygame.draw.rect(surface, self.OBS_EDGE, rect, 1)
            mx,my = rect.centerx, rect.centery
            d = sc(3)
            pygame.draw.line(surface,self.OBS_EDGE,(mx-d,my-d),(mx+d,my+d),1)
            pygame.draw.line(surface,self.OBS_EDGE,(mx+d,my-d),(mx-d,my+d),1)


class Level1Map(GameMap):
    BG_TOP=(14,48,26); BG_BOT=(8,32,16); GRID_CLR=(20,58,34)
    WALL_CLR=(50,66,58); WALL_IN=(34,48,40)
    def _load_obstacles(self): self.obstacles=[]; self._build_grid()

class Level2Map(GameMap):
    BG_TOP=(18,18,40); BG_BOT=(10,10,28); GRID_CLR=(26,28,52)
    WALL_CLR=(55,55,85); WALL_IN=(38,38,62)
    OBS_CLR=(65,44,88); OBS_IN=(46,30,66); OBS_EDGE=(140,95,180)
    def _load_obstacles(self): self.obstacles=list(NIVEL2_COORDS); self._build_grid()

class Level3Map(GameMap):
    BG_TOP=(14,10,34); BG_BOT=(8,6,22); GRID_CLR=(20,18,48)
    WALL_CLR=(52,48,85); WALL_IN=(36,32,62)
    OBS_CLR=(78,24,58); OBS_IN=(55,14,40); OBS_EDGE=(210,70,140)
    def _load_obstacles(self):
        random.seed(42)
        spawns = [(5,12),(24,12)]
        obs = []
        attempts = 0
        while len(obs)<16 and attempts<600:
            attempts+=1
            c=random.randint(2,COLS-3); r=random.randint(2,ROWS-3)
            if (c,r) not in obs and all(math.hypot(c-sx,r-sy)>=4 for sx,sy in spawns):
                obs.append((c,r))
        self.obstacles=obs; self._build_grid()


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
        self._score_pop = []      # [(texto, x, y, timer)] para mostrar puntos flotantes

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
        self._score_pop.append([f'+{points}', px, py, 1.2])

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

    def set_level(self, level):
        self.level = level
        self._base_tick    = TICK_BY_LEVEL.get(level, 0.15)
        self.tick_interval = self._base_tick
        self.color         = SNAKE_COLORS.get(level, SNAKE_COLORS[1])[self.player_id]

    def apply_effect(self, effect):
        self.effects.append(effect)

    def update(self, dt):
        if not self.alive: return
        if self._flash > 0: self._flash = max(0.0, self._flash-dt)
        self.tick_timer += dt
        if self.tick_timer >= self.tick_interval:
            self.tick_timer = 0.0
            self.move()
        self.effects = [e for e in self.effects if e.update(self, dt)]
        # actualizar popups
        self._score_pop = [[t, x, y-dt*28, tm-dt]
                           for t,x,y,tm in self._score_pop if tm > 0]

    def draw(self, surface):
        if not self.alive: return
        cs   = SCR.CS
        t    = pygame.time.get_ticks()/1000.0
        n    = len(self.body)
        col  = self.color
        flash = self._flash > 0 and (int(self._flash*16)%2==0)

        for i,(c,r) in enumerate(self.body):
            cx = c*cs + SCR.OX + cs//2
            cy = r*cs + SCR.HH  + cs//2
            rad = max(2, cs//2 - 2)

            if flash:
                pygame.draw.circle(surface, WHITE, (cx,cy), rad)
                continue

            frac  = 1.0 - (i/max(1,n-1))*0.42
            base  = tuple(int(ch*frac) for ch in col)

            if i == 0:
                # cabeza brillante
                hc = tuple(min(255,ch+80) for ch in col)
                # halo
                draw_neon_circle(surface, hc, (cx,cy), rad, glow_layers=2)
                pygame.draw.circle(surface, hc, (cx,cy), rad)

                # ojos
                odx,ody = DELTAS[self.direction]
                perp    = (-ody, odx)
                for sign in (+1,-1):
                    ex = cx + odx*(rad-sc(3)) + perp[0]*sign*sc(3)
                    ey = cy + ody*(rad-sc(3)) + perp[1]*sign*sc(3)
                    pygame.draw.circle(surface, WHITE, (int(ex),int(ey)), max(1,sc(2)))
                    pygame.draw.circle(surface, BLACK, (int(ex),int(ey)), max(1,sc(1)))

                # lengua animada
                if int(t*5)%4 < 2 and not self.effects:
                    tip  = (cx+odx*(rad+sc(5)), cy+ody*(rad+sc(5)))
                    base_pt = (cx+odx*rad, cy+ody*rad)
                    pygame.draw.line(surface,(220,40,40), base_pt, tip, sc(2))
                    pygame.draw.circle(surface,(220,40,40),
                                       (tip[0]-ody*sc(2), tip[1]+odx*sc(2)), sc(1))
                    pygame.draw.circle(surface,(220,40,40),
                                       (tip[0]+ody*sc(2), tip[1]-odx*sc(2)), sc(1))
            else:
                r2 = max(2, rad-(1 if i > n*0.65 else 0))
                pygame.draw.circle(surface, (8,10,18), (cx,cy), r2+1)
                pygame.draw.circle(surface, base, (cx,cy), r2)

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
        for txt, px, py, _ in self._score_pop:
            s = f_small.render(txt, True, GOLD)
            surface.blit(s, (int(px)-s.get_width()//2, int(py)))


# ═══════════════════════════════════════════════════════════════════════════
# COLISIONES
# ═══════════════════════════════════════════════════════════════════════════
class CollisionManager:
    @staticmethod
    def check_all(snake, other, game_map, apples):
        if not snake.alive: return
        head = snake.body[0]
        if game_map.is_wall(head) or game_map.is_obstacle(head):
            snake.lose_life();  return
        if head in snake.body[1:]:
            snake.lose_life();  return
        if other.alive and head in other.body:
            snake.lose_life();  return
        for apple in apples[:]:
            if head == apple.position:
                apple.on_consume(snake)
                snake.score += apple.points
                snake.add_score_popup(apple.points)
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
        self.volume = 0.65
        self.sfx    = {}
        base = os.path.dirname(os.path.abspath(__file__))
        self._dir = os.path.join(base, 'assets')
        for name in ('eat','collision','win','lose'):
            p = os.path.join(self._dir, f'{name}.wav')
            try:
                if os.path.exists(p): self.sfx[name] = pygame.mixer.Sound(p)
            except Exception: pass

    def play_music(self, level):
        track = f'music_level{level}.mp3'
        if self.current_track == track: return
        p = os.path.join(self._dir, track)
        try:
            pygame.mixer.music.fadeout(500)
            if os.path.exists(p):
                pygame.mixer.music.load(p)
                pygame.mixer.music.set_volume(self.volume)
                pygame.mixer.music.play(-1)
            self.current_track = track
        except Exception: self.current_track = None

    def stop_music(self):
        try: pygame.mixer.music.fadeout(500)
        except Exception: pass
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

    def _fonts(self):
        hh = SCR.HH
        return (_font(max(14,int(hh*0.38)),bold=True),
                _font(max(11,int(hh*0.27)),bold=True),
                _font(max(10,int(hh*0.20))))

    def draw(self, surface, p1, p2, time_left, level):
        hh = SCR.HH
        W  = SCR.W
        f_large, f_med, f_small = self._fonts()

        # fondo HUD con gradiente
        draw_gradient(surface, pygame.Rect(0,0,W,hh), (14,17,28), (10,12,22))

        # línea inferior brillante
        ly = hh - sc(3)
        pygame.draw.rect(surface, ACCENT, pygame.Rect(0,ly,W,sc(3)))

        margin = sc(10)
        ph = hh - sc(18)

        # ── panel J1 ────────────────────────────────────────────────────────
        pw = min(240, (W - 230)//2 - sc(8))
        r1 = pygame.Rect(margin, sc(8), max(150,pw), ph)
        draw_panel(surface, r1, bg=PANEL_BG, border=p1.color, bw=1, r=5)
        self._draw_player(surface, p1, r1, 'left',  f_med, f_small)

        # ── centro ──────────────────────────────────────────────────────────
        cw = min(220, int(W*0.28))
        cr = pygame.Rect(W//2-cw//2, sc(8), cw, ph)
        tc = RED_CLR if time_left<10 else (GOLD if time_left<20 else ACCENT)
        draw_panel(surface, cr, bg=PANEL_BG, border=tc, bw=2, r=5)

        lv_s = f_small.render(f'NIVEL  {level}', True, DIM_TEXT)
        surface.blit(lv_s, (cr.centerx-lv_s.get_width()//2, cr.y+sc(5)))

        mins = int(time_left)//60;  secs = int(time_left)%60
        t_s  = f_large.render(f'{mins:02d}:{secs:02d}', True, tc)
        surface.blit(t_s, (cr.centerx-t_s.get_width()//2,
                           cr.y + sc(5) + lv_s.get_height() + sc(2)))

        # ── panel J2 ────────────────────────────────────────────────────────
        r2 = pygame.Rect(W-margin-max(150,pw), sc(8), max(150,pw), ph)
        draw_panel(surface, r2, bg=PANEL_BG, border=p2.color, bw=1, r=5)
        self._draw_player(surface, p2, r2, 'right', f_med, f_small)

    def _draw_player(self, surface, p, rect, align, f_med, f_small):
        hs  = max(10, int(SCR.HH * 0.18))
        pad = sc(8)

        # nombre
        ns = f_med.render(p.name, True, p.color)
        nx = rect.x+pad if align=='left' else rect.right-ns.get_width()-pad
        surface.blit(ns, (nx, rect.y+sc(5)))

        # corazones
        hy = rect.y + sc(28)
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
    _LABELS = ['▶  Iniciar Juego','🏆  Ver Ranking','✕  Salir']
    _ACTS   = ['start','ranking','quit']

    def __init__(self): self._build()

    def _build(self):
        self.f_title = _font(max(28, SCR.H//9),  bold=True)
        self.f_sub   = _font(max(11, SCR.H//42))
        self.f_btn   = _font(max(13, SCR.H//34))
        rects, _ = _btn_layout(3, 0.34, 0.074, 0.50, 0.105)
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

        # líneas diagonales decorativas
        for i in range(-H, W+H, max(40, sc(55))):
            pygame.draw.line(surface,(18,23,38),(i,0),(i+H,H),1)

        # título
        title_txt = 'SNAKE CASE'
        ty = int(H*0.14)
        sh = self.f_title.render(title_txt, True, (0,50,36))
        ts = self.f_title.render(title_txt, True, ACCENT)
        tx = W//2 - ts.get_width()//2
        surface.blit(sh, (tx+4, ty+4))
        surface.blit(ts, (tx,   ty))

        # subtítulo
        sub = self.f_sub.render(
            'dos jugadores  ·  tres niveles  ·  manzanas especiales', True, DIM_TEXT)
        surface.blit(sub, (W//2-sub.get_width()//2,
                           ty+ts.get_height()+sc(8)))

        sep_y = ty + ts.get_height() + sc(32)
        pygame.draw.rect(surface, ACCENT,
                         pygame.Rect(W//2-100, sep_y, 200, sc(2)))

        for b in self.buttons:
            draw_button(surface, b['rect'], b['label'], self.f_btn, b['hover'])

        hint = self.f_sub.render(
            'J1: WASD   J2: ↑↓←→   Pausa: ESC   Pantalla completa: F', True, (42,52,72))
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
                if r.collidepoint(event.pos): self.active=i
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
        W = SCR.W
        t = self.f_title.render('JUGADORES', True, ACCENT)
        ty = int(SCR.H*0.10)
        surface.blit(t, (W//2-t.get_width()//2, ty))
        pygame.draw.rect(surface, ACCENT,
                         pygame.Rect(W//2-60, ty+t.get_height()+sc(4), 120, sc(2)))

        sub = self.f_label.render(
            'Ingresa los nombres · TAB para cambiar · ENTER para jugar', True, DIM_TEXT)
        surface.blit(sub, (W//2-sub.get_width()//2, ty+t.get_height()+sc(16)))

        FC = [SNAKE_COLORS[1][0], SNAKE_COLORS[1][1]]
        for i,(rect,ly) in enumerate(zip(self._frects, self._lys)):
            active = (i==self.active)
            fc = FC[i]
            info = self._INFO[i]
            lbl = self.f_label.render(info['label'], True, fc)
            surface.blit(lbl, (rect.x, ly))
            draw_panel(surface, rect, bg=(22,28,48),
                       border=fc if active else BORDER_CLR, bw=2 if active else 1)
            txt   = self.names[i]
            shown = txt if txt else info['default']
            color = WHITE if txt else DIM_TEXT
            ts    = self.f_input.render(shown, True, color)
            surface.blit(ts, (rect.x+sc(12), rect.centery-ts.get_height()//2))
            if active and (pygame.time.get_ticks()//500)%2==0:
                cx_ = rect.x+sc(12)+ts.get_width()+sc(2)
                pygame.draw.rect(surface, ACCENT,
                                 pygame.Rect(cx_, rect.centery-ts.get_height()//2,
                                             sc(2), ts.get_height()))

        draw_button(surface, self._btn['rect'], self._btn['label'],
                    self.f_btn, self._btn['hover'])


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
            {'name':p1.name,'score':p1.score,'level':level,'alive':p1.alive,'color':p1.color},
            {'name':p2.name,'score':p2.score,'level':level,'alive':p2.alive,'color':p2.color},
        ]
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

        tc  = GOLD if self.victory else RED_CLR
        txt = '¡VICTORIA!' if self.victory else 'GAME OVER'
        ts  = self.f_big.render(txt, True, tc)
        ty  = int(H*0.07)
        surface.blit(ts, (W//2-ts.get_width()//2, ty))

        ms = self.f_msg.render(self.msg, True, DIM_TEXT)
        surface.blit(ms, (W//2-ms.get_width()//2, ty+ts.get_height()+sc(5)))

        sep = ty+ts.get_height()+sc(28)
        pygame.draw.rect(surface, BORDER_CLR,
                         pygame.Rect(W//2-200, sep, 400, 1))

        tw  = min(640, int(W*0.84))
        tx0 = W//2-tw//2
        cx0 = [tx0+int(tw*0.16), tx0+int(tw*0.52), tx0+int(tw*0.78)]
        for h,hx in zip(['JUGADOR','PUNTOS','NIVEL'], cx0):
            hs = self.f_label.render(h, True, DIM_TEXT)
            surface.blit(hs, (hx-hs.get_width()//2, sep+sc(10)))
        pygame.draw.rect(surface, BORDER_CLR,
                         pygame.Rect(tx0, sep+sc(30), tw, 1))

        rh = max(50, int(H*0.115))
        for ri,r in enumerate(self.results):
            ry  = sep+sc(36)+ri*(rh+sc(6))
            bg  = (26,34,52) if ri==0 else (20,26,44)
            row = pygame.Rect(tx0, ry, tw, rh)
            draw_panel(surface, row, bg=bg, border=r['color'], bw=1, r=4)

            for val,hx,fc in [
                (r['name'],  cx0[0], r['color']),
                (f"{r['score']:,}", cx0[1], GOLD),
                (str(r['level']),   cx0[2], WHITE),
            ]:
                s = self.f_label.render(val, True, fc)
                surface.blit(s, (hx-s.get_width()//2, ry+rh//2-s.get_height()//2))

            st_c = ACCENT if r['alive'] else RED_CLR
            st   = self.f_msg.render('✓ vivo' if r['alive'] else '✗ eliminado', True, st_c)
            surface.blit(st, (tx0+sc(8), ry+rh//2-st.get_height()//2))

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

        ty = int(H*0.05)
        t  = self.f_title.render('RANKING  TOP  10', True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, ty))
        pygame.draw.rect(surface, GOLD,
                         pygame.Rect(W//2-90, ty+t.get_height()+sc(4), 180, sc(2)))

        tw  = min(700, int(W*0.90))
        tx0 = W//2-tw//2
        CX  = [tx0+int(tw*.06), tx0+int(tw*.22),
               tx0+int(tw*.62), tx0+int(tw*.84)]
        hy  = ty+t.get_height()+sc(18)
        for h,hx in zip(['#','NOMBRE','PUNTOS','NIV'], CX):
            hs = self.f_head.render(h, True, DIM_TEXT)
            surface.blit(hs, (hx, hy))
        pygame.draw.rect(surface, BORDER_CLR,
                         pygame.Rect(tx0, hy+sc(20), tw, 1))

        rh = max(26, int((H*0.70)/10))
        for i,e in enumerate(ranking[:10]):
            ry  = hy+sc(26)+i*(rh+sc(2))
            bg  = (24,32,50) if i%2==0 else (18,24,42)
            pygame.draw.rect(surface, bg, pygame.Rect(tx0, ry, tw, rh))
            medal = {0:GOLD,1:(210,210,210),2:(200,130,60)}.get(i, DIM_TEXT)
            for val,hx,fc in [
                (str(i+1),         CX[0], medal),
                (e.get('name','?'),CX[1], WHITE),
                (f"{e.get('score',0):,}", CX[2], GOLD),
                (str(e.get('level',1)),   CX[3], ACCENT),
            ]:
                s = self.f_row.render(val, True, fc)
                surface.blit(s, (hx, ry+rh//2-s.get_height()//2))

        if not ranking:
            emp = self.f_row.render('Aún no hay partidas registradas.', True, DIM_TEXT)
            surface.blit(emp, (W//2-emp.get_width()//2, int(H*0.45)))

        draw_button(surface, self._btn['rect'], self._btn['label'],
                    self.f_btn, self._btn['hover'])


# ── Transición de nivel ────────────────────────────────────────────────────
class WinLevelScreen:
    DURATION = 3.0
    def __init__(self):
        self.timer = 0.0

    def reset(self): self.timer = 0.0
    def update(self, dt): self.timer+=dt; return self.timer < self.DURATION

    def draw(self, surface, level):
        W,H = SCR.W, SCR.H
        draw_alpha(surface,(4,6,14),pygame.Rect(0,0,W,H),alpha=212)
        f_big = _font(max(22, H//10), bold=True)
        f_sub = _font(max(12, H//34))
        t  = f_big.render(f'¡NIVEL {level} COMPLETADO!', True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, H//2-sc(50)))
        prog = 1.0 - self.timer/self.DURATION
        bw = min(300, int(W*0.40))
        bx = W//2-bw//2; by = H//2+sc(20)
        pygame.draw.rect(surface,BORDER_CLR,pygame.Rect(bx-1,by-1,bw+2,sc(12)+2))
        pygame.draw.rect(surface,ACCENT,pygame.Rect(bx,by,max(1,int(bw*prog)),sc(12)))
        sub = f_sub.render('Cargando siguiente nivel...', True, DIM_TEXT)
        surface.blit(sub, (W//2-sub.get_width()//2, by+sc(20)))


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

        # órbita de partículas doradas
        for i in range(30):
            a   = (i/30)*2*math.pi + t_sec*0.7
            # dos radios para dar sensación de profundidad
            rx  = int(W//2 + math.cos(a) * W*0.30)
            ry  = int(H//2 + math.sin(a) * H*0.24)
            r   = max(2, int(3 + math.sin(a*3+t_sec)*2))
            pygame.draw.circle(surface, GOLD, (rx,ry), r)
            # estela
            a2  = a - 0.20
            rx2 = int(W//2 + math.cos(a2)*W*0.30)
            ry2 = int(H//2 + math.sin(a2)*H*0.24)
            pygame.draw.line(surface,(110,80,0),(rx2,ry2),(rx,ry),1)

        t  = self.f_big.render('¡VICTORIA TOTAL!', True, GOLD)
        surface.blit(t, (W//2-t.get_width()//2, int(H*0.22)))

        for i,msg in enumerate(['¡Has completado los 3 niveles!',
                                 '¡Eres un maestro de las serpientes!']):
            s = self.f_sub.render(msg, True, ACCENT if i==0 else DIM_TEXT)
            surface.blit(s, (W//2-s.get_width()//2, int(H*0.38)+i*sc(32)))

        draw_button(surface, self._btn['rect'], self._btn['label'],
                    self.f_btn, self._btn['hover'])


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
        pygame.mixer.init()
        _init_stars()
        self.screen = pygame.display.set_mode((800,600), pygame.RESIZABLE)
        pygame.display.set_caption('🐍  Snake Case')
        SCR.apply(800,600)
        self.clock   = pygame.time.Clock()
        self.state   = 'MENU'
        self.running = True
        self._scores_saved = False

        self.level_manager  = LevelManager()
        self.score_manager  = ScoreManager()
        self.sound_manager  = SoundManager()
        self.apple_spawner  = AppleSpawner()
        self.players: list  = []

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

    # ── estado ─────────────────────────────────────────────────────────────
    def change_state(self, new_state):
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
        n1,n2 = self.player_setup.get_names()
        s1 = self.players[0].score if keep_scores and self.players else 0
        s2 = self.players[1].score if keep_scores and self.players else 0
        self.players = [Snake(0,n1,(5,12),from_level),
                        Snake(1,n2,(24,12),from_level)]
        if keep_scores:
            self.players[0].score=s1; self.players[1].score=s2

    def update_game(self, dt):
        for s in self.players:
            if s.alive: s.update(dt)
        for s in self.players:
            if s.alive:
                other = self.players[1-s.player_id]
                CollisionManager.check_all(s, other,
                    self.level_manager.game_map, self.apple_spawner.apples)
        self.apple_spawner.update(dt, self.level_manager.game_map, self.players)
        self.level_manager.update(dt)
        self._check_end()

    def _check_end(self):
        if self.state != 'PLAYING': return
        all_dead = not any(p.alive for p in self.players)
        if all_dead:
            self._end_game(False); return
        if self.level_manager.is_complete():
            if self.level_manager.current_level >= 3:
                self._end_game(True)
            else:
                self.change_state('WIN_LEVEL')
                self.win_level_screen.reset()

    def _apply_time_bonus(self):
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
        self._apply_time_bonus()
        self._save_scores()
        self.game_over_screen.set_results(
            victory, self.players[0], self.players[1],
            self.level_manager.current_level)
        self.change_state('WIN_GAME' if victory else 'GAMEOVER')

    def _draw_game(self):
        self.level_manager.game_map.draw(self.screen)
        self.apple_spawner.draw(self.screen)
        for s in self.players: s.draw(self.screen)
        self.hud.draw(self.screen,
                      self.players[0], self.players[1],
                      self.level_manager.timer,
                      self.level_manager.current_level)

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
                elif act=='ranking': self.change_state('RANKING')
                elif act=='quit':    self.running=False

            elif self.state == 'PLAYER_SETUP':
                act = self.player_setup.handle_event(event)
                if act=='play':
                    self.reset_game(1); self.change_state('PLAYING')

            elif self.state == 'PLAYING':
                if event.type == pygame.KEYDOWN:
                    k = event.key
                    if   k==pygame.K_ESCAPE: self.change_state('PAUSED')
                    elif k==pygame.K_w:      self.players[0].set_direction('UP')
                    elif k==pygame.K_s:      self.players[0].set_direction('DOWN')
                    elif k==pygame.K_a:      self.players[0].set_direction('LEFT')
                    elif k==pygame.K_d:      self.players[0].set_direction('RIGHT')
                    elif k==pygame.K_UP:     self.players[1].set_direction('UP')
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

            elif self.state == 'WIN_GAME':
                act = self.win_game_screen.handle_event(event)
                if act=='menu':      self.change_state('MENU')

    # ── update ─────────────────────────────────────────────────────────────
    def update(self, dt):
        if self.state == 'PLAYING':
            self.update_game(dt)
        elif self.state == 'WIN_LEVEL':
            if not self.win_level_screen.update(dt):
                n1,n2 = self.players[0].name, self.players[1].name
                s1,s2 = self.players[0].score,self.players[1].score
                if self.level_manager.next_level():
                    self.apple_spawner.clear()
                    self._scores_saved = False
                    lv = self.level_manager.current_level
                    self.players = [Snake(0,n1,(5,12),lv),
                                    Snake(1,n2,(24,12),lv)]
                    self.players[0].score=s1; self.players[1].score=s2
                    self.change_state('PLAYING')
                else:
                    self._apply_time_bonus(); self._save_scores()
                    self.change_state('WIN_GAME')

    # ── draw ───────────────────────────────────────────────────────────────
    def draw(self):
        s = self.state
        if   s=='MENU':         self.menu_screen.draw(self.screen)
        elif s=='PLAYER_SETUP': self.player_setup.draw(self.screen)
        elif s=='PLAYING':      self._draw_game()
        elif s=='PAUSED':       self._draw_game(); self.pause_menu.draw(self.screen)
        elif s=='WIN_LEVEL':
            self._draw_game()
            self.win_level_screen.draw(self.screen,self.level_manager.current_level)
        elif s=='GAMEOVER':     self.game_over_screen.draw(self.screen)
        elif s=='WIN_GAME':     self.win_game_screen.draw(self.screen)
        elif s=='RANKING':
            self.ranking_screen.draw(self.screen,self.score_manager.get_ranking())
        pygame.display.flip()

    # ── loop ───────────────────────────────────────────────────────────────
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
