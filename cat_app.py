"""Desktop Pet Cat - a tiny, very affectionate black cat that lives on your taskbar.

Interactions
  * Stroke it with the mouse (just wiggle the cursor over it) -> purrs, hearts
  * Click            -> it talks to you          * Click its nose -> boop!
  * Double-click     -> happy hop                * Drag           -> pick it up / throw it
  * Triple-click     -> wave goodbye and close
  * Rub its belly too long... at your own risk
  * Move the cursor quickly near it -> it hunts and pounces on your cursor
  * Right-click      -> treats, yarn, nap, sound, rename, goodbye
"""
import ctypes
import json
import math
import os
import random
import time
import tkinter as tk
import traceback
from datetime import datetime
from tkinter import simpledialog

from PIL import ImageTk

import sounds
import sprites

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = '#ff00ff'
TICK_MS = 33
WIN_W, WIN_H = 220, 250
CAT_W, CAT_H = sprites.W * sprites.SCALE, sprites.H * sprites.SCALE
CAT_X0 = (WIN_W - CAT_W) // 2
CAT_Y0 = WIN_H - CAT_H
GRAVITY = 0.9

SAVE_DIR = os.path.join(os.environ.get('APPDATA', HERE), 'DesktopPetCat')
SAVE_PATH = os.path.join(SAVE_DIR, 'save.json')
LOG_PATH = os.path.join(SAVE_DIR, 'error.log')
DEFAULT_SAVE = {'name': 'Mochi', 'sound': True, 'affection': 10.0, 'fullness': 70.0,
                'treats': 0, 'pets': 0, 'last_seen': 0}

LINES = {
    'click': ['mrrp?', 'mew!', 'nya~', 'hi hi!', 'mrow?', 'pet me?', '♥', 'hehe'],
    'boop': ['boop!', 'hehe', 'eep!', 'mlem'],
    'happy': ['purrrr ♥', 'more pls', 'hehe ♥', 'I love you!', 'mrrrr~', 'right there ♥'],
    'belly': ['hmph!', 'not the belly!', 'nope!', "it's a trap!"],
    'held': ['mew?!', 'eep!', 'up up?'],
    'held_long': ['put me down~', '...', 'mrrr.', 'I can walk!'],
    'thrown': ['wheee!', 'nyaaa!', 'woah!'],
    'land': ['ta-da!', 'nailed it', '10/10'],
    'hop': ['wheee!', 'boing!', 'hup!', 'yay!'],
    'treat': ['!!!', 'FISH!', 'for me?!'],
    'yum': ['yum!', 'nom nom ♥', 'tasty!', 'more?'],
    'hungry': ['hungry~', 'snack?', 'feed me~', 'fish pls'],
    'yarn': ['yarn!!', 'mine!', '!!'],
    'bored': ['...meh', 'done.', 'tired now'],
    'wake': ['*yawn*', 'mrrm?', '5 more min...'],
    'hunt': ['!', 'I see you...', 'got you!'],
    'bye': ['bye bye!', 'see you!', 'come back soon ♥'],
}


def work_area(root):
    """Usable desktop rectangle (excludes the taskbar)."""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [('l', ctypes.c_long), ('t', ctypes.c_long),
                        ('r', ctypes.c_long), ('b', ctypes.c_long)]
        r = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0):
            return r.l, r.t, r.r, r.b
    except Exception:
        pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def load_save():
    data = dict(DEFAULT_SAVE)
    try:
        with open(SAVE_PATH, encoding='utf-8') as f:
            data.update(json.load(f))
    except Exception:
        pass
    return data


def velocity(hist, now):
    """Pointer velocity in px/tick from a list of (t, x, y)."""
    recent = [h for h in hist if now - h[0] < 0.1]
    if len(recent) < 2:
        return 0.0, 0.0
    (t0, x0, y0), (t1, x1, y1) = recent[0], recent[-1]
    dt = max(t1 - t0, 1e-3)
    k = TICK_MS / 1000 / dt
    return (x1 - x0) * k, (y1 - y0) * k


def make_window(root, w, h):
    win = tk.Toplevel(root) if root else tk.Tk()
    win.overrideredirect(True)
    win.attributes('-topmost', True)
    win.config(bg=KEY)
    win.wm_attributes('-transparentcolor', KEY)
    cv = tk.Canvas(win, width=w, height=h, bg=KEY, highlightthickness=0, bd=0)
    cv.pack()
    return win, cv


class Toy:
    """A yarn ball or fish treat: its own little window with simple physics."""

    def __init__(self, cat, kind, x, y):
        self.cat, self.kind = cat, kind
        if kind == 'yarn':
            self.frames = [ImageTk.PhotoImage(sprites.yarn(r)) for r in range(4)]
        else:
            self.frames = [ImageTk.PhotoImage(sprites.fish())]
        self.w, self.h = self.frames[0].width(), self.frames[0].height()
        self.win, self.cv = make_window(cat.root, self.w, self.h)
        self.item = self.cv.create_image(0, 0, anchor='nw', image=self.frames[0])
        self.x, self.y = x - self.w / 2, y - self.h / 2
        self.vx, self.vy = random.uniform(-2, 2), 0.0
        self.roll = 0.0
        self.held = False
        self.hist = []
        self.alive = True
        self.last_moved = time.monotonic()
        self._pos = None
        self.cv.bind('<ButtonPress-1>', self.grab)
        self.cv.bind('<B1-Motion>', self.drag)
        self.cv.bind('<ButtonRelease-1>', self.throw)
        self.cv.bind('<Button-3>', lambda e: cat.remove_toy(self))
        self.place()

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def bottom(self):
        return self.y + self.h

    @property
    def on_ground(self):
        return self.bottom >= self.cat.floor - 2 and abs(self.vy) < 1.5

    def place(self):
        pos = (int(self.x), int(self.y))
        if pos != self._pos:
            self._pos = pos
            self.win.geometry(f'{self.w}x{self.h}+{pos[0]}+{pos[1]}')

    def grab(self, e):
        self.held = True
        self.gdx, self.gdy = e.x_root - self.x, e.y_root - self.y
        self.hist = [(time.monotonic(), e.x_root, e.y_root)]

    def drag(self, e):
        if not self.held:
            return
        now = time.monotonic()
        self.x, self.y = e.x_root - self.gdx, e.y_root - self.gdy
        self.hist = [h for h in self.hist if now - h[0] < 0.2] + [(now, e.x_root, e.y_root)]
        self.last_moved = now
        self.place()

    def throw(self, e):
        if not self.held:
            return
        self.held = False
        vx, vy = velocity(self.hist, time.monotonic())
        self.vx, self.vy = max(-30, min(30, vx)), max(-30, min(30, vy))
        self.cat.on_toy_thrown(self)

    def kick(self, vx, vy):
        self.vx, self.vy = vx, vy
        self.last_moved = time.monotonic()

    def step(self, now):
        if self.held:
            return
        c = self.cat
        self.vy += GRAVITY * 0.8
        self.x += self.vx
        self.y += self.vy
        if self.bottom >= c.floor:
            self.y = c.floor - self.h
            self.vy = -self.vy * 0.5 if abs(self.vy) > 3 else 0.0
            self.vx *= 0.94 if self.kind == 'yarn' else 0.7
            if abs(self.vx) < 0.15:
                self.vx = 0.0
        if self.x < c.left:
            self.x, self.vx = c.left, abs(self.vx) * 0.7
        elif self.x + self.w > c.right:
            self.x, self.vx = c.right - self.w, -abs(self.vx) * 0.7
        if abs(self.vx) > 0.3 or abs(self.vy) > 0.5:
            self.last_moved = now
        if self.kind == 'yarn':
            self.roll += self.vx / 10
            self.cv.itemconfig(self.item, image=self.frames[int(self.roll) % 4])
        self.place()

    def destroy(self):
        self.alive = False
        self.win.destroy()


class Cat:
    def __init__(self):
        self.root, self.canvas = make_window(None, WIN_W, WIN_H)
        self.root.title('Desktop Pet Cat')
        self.save = load_save()
        self.sound = sounds.SoundPlayer(enabled=self.save['sound'])
        self.left, self.top, self.right, self.floor = work_area(self.root)
        self.ground_y = self.floor - WIN_H
        self.min_x = self.left - CAT_X0
        self.max_x = self.right - CAT_X0 - CAT_W

        self.cat_item = self.canvas.create_image(CAT_X0, CAT_Y0, anchor='nw')
        self.photos = {}
        self.cur_key = None
        self.cur_pil = None
        self.head = (CAT_W // 2, 80)
        self.bubble_item = None
        self.bubble_photo = None
        self.bubble_until = 0
        self.particles = []
        self.part_photos = {k: ImageTk.PhotoImage(sprites.particle(k))
                            for k in ('heart', 'bigheart', 'spark', 'z', 'note', 'bang', 'question')}
        fish = sprites.fish()
        # the treat gets smaller with every bite while the cat eats it
        self.food_photos = [ImageTk.PhotoImage(fish.crop((0, 0, round(fish.width * k), fish.height)))
                            for k in (1.0, 0.7, 0.45, 0.2)]
        self.food_item = self.canvas.create_image(CAT_X0 + CAT_W // 2, WIN_H, anchor='s',
                                                  state='hidden')
        self.food_frame = None

        now = time.monotonic()
        self.now = now
        self.x = random.uniform(self.min_x + 200, self.max_x - 100)
        self.y = self.top - WIN_H + 40.0
        self.vx = self.vy = 0.0
        self.facing = 1
        self.state = 'air'
        self.air_kind = 'drop'
        self.action = None
        self.action_end = 0
        self.action_then = None
        self.target_x = None
        self.purpose = None
        self.speed = 2.2
        self.walk_dist = 0.0
        self.gaze = (0, 0)
        self.blink_until = 0
        self.next_blink = now + 2
        self.next_idle = now + 6
        self.last_interaction = now
        self.squash_until = 0
        self.stroke = 0.0
        self.pet_started = 0
        self.belly_time = 0.0
        self.belly_limit = random.uniform(2.5, 5)
        self.pet_cooldown = 0
        self.next_heart = 0
        self.sleep_pet = False
        self.next_z = 0
        self.held_since = 0
        self.held_complained = False
        self.ptr_hist = []
        self.last_ptr = self.root.winfo_pointerxy()
        self.hunt = 0.0
        self.hunt_cooldown = now + 15
        self.press = None
        self.click_job = None
        self.skip_release = False
        self.yarn = None
        self.treat = None
        self.playful_until = 0
        self.next_swipe = 0
        self.quitting = False
        self.last_save = now
        self._pos = None
        self.greeted = False

        cv = self.canvas
        cv.bind('<ButtonPress-1>', self.on_press)
        cv.bind('<B1-Motion>', self.on_drag)
        cv.bind('<ButtonRelease-1>', self.on_release)
        cv.bind('<Double-Button-1>', self.on_double)
        cv.bind('<Triple-Button-1>', self.on_triple)
        cv.bind('<Button-3>', self.show_menu)

        self.place()
        self.root.after(TICK_MS, self.tick)

    # ------------------------------------------------------------ helpers
    @property
    def name(self):
        return self.save.get('name') or 'Mochi'

    @property
    def cx(self):
        return self.x + WIN_W / 2

    def head_screen(self):
        return self.x + CAT_X0 + self.head[0], self.y + CAT_Y0 + self.head[1]

    def place(self):
        pos = (int(self.x), int(self.y))
        if pos != self._pos:
            self._pos = pos
            self.root.geometry(f'{WIN_W}x{WIN_H}+{pos[0]}+{pos[1]}')

    def hit(self, px, py):
        """Is the screen point over the cat's body? Returns (over, region)."""
        if self.cur_pil is None:
            return False, None
        lx, ly = int(px - self.x - CAT_X0), int(py - self.y - CAT_Y0)
        if 0 <= lx < CAT_W and 0 <= ly < CAT_H and self.cur_pil.getpixel((lx, ly))[3]:
            hx, hy = self.head
            if abs(lx - hx) <= 4 * sprites.SCALE and hy + 3 * sprites.SCALE <= ly <= hy + 10 * sprites.SCALE:
                return True, 'nose'
            return True, ('head' if ly < hy + 11 * sprites.SCALE else 'body')
        return False, None

    def say(self, key_or_text, dur=2.2):
        text = random.choice(LINES[key_or_text]) if key_or_text in LINES else key_or_text
        img = sprites.bubble(text)
        self.bubble_img = img
        self.bubble_photo = ImageTk.PhotoImage(img)
        self.bubble_size = img.size
        if self.bubble_item is None:
            self.bubble_item = self.canvas.create_image(0, 0, anchor='nw')
        self.canvas.itemconfig(self.bubble_item, image=self.bubble_photo, state='normal')
        self.canvas.tag_raise(self.bubble_item)
        self.bubble_until = self.now + dur
        self.position_bubble()

    def position_bubble(self):
        if self.bubble_item is None:
            return
        bw, bh = self.bubble_size
        hx, hy = self.head
        x = max(2, min(WIN_W - bw - 2, CAT_X0 + hx - bw // 2))
        y = max(0, CAT_Y0 + hy - 17 * sprites.SCALE - bh)
        self.canvas.coords(self.bubble_item, x, y)

    def emit(self, kind, n=1, spread=40, vy=-1.4, life=1.3, dx=0, x=None, y=None):
        hx, hy = self.head
        for _ in range(n):
            px = (CAT_X0 + hx + dx if x is None else x) + random.uniform(-spread, spread)
            py = (CAT_Y0 + hy - 12 * sprites.SCALE if y is None else y) + random.uniform(-6, 6)
            item = self.canvas.create_image(px, py, image=self.part_photos[kind], anchor='center')
            self.particles.append({'item': item, 'x': px, 'y': py, 'vx': random.uniform(-0.4, 0.4),
                                   'vy': vy * random.uniform(0.8, 1.2), 'end': self.now + life,
                                   'kind': kind, 'seed': random.random() * 6})
        if self.bubble_item is not None:
            self.canvas.tag_raise(self.bubble_item)

    def start_action(self, name, dur, then=None):
        self.action, self.action_end, self.action_then = name, self.now + dur, then

    def touch(self):
        self.last_interaction = self.now

    def love(self, amount):
        self.save['affection'] = max(0.0, min(100.0, self.save['affection'] + amount))

    # ------------------------------------------------------------ main loop
    def tick(self):
        try:
            self.step()
        except Exception:
            try:
                os.makedirs(SAVE_DIR, exist_ok=True)
                with open(LOG_PATH, 'a', encoding='utf-8') as f:
                    f.write(traceback.format_exc() + '\n')
            except Exception:
                pass
        try:
            self.root.after(TICK_MS, self.tick)
        except tk.TclError:   # window already destroyed
            pass

    def step(self):
        now = self.now = time.monotonic()
        px, py = self.root.winfo_pointerxy()
        self.ptr_hist = [h for h in self.ptr_hist if now - h[0] < 0.25] + [(now, px, py)]
        moved = math.hypot(px - self.last_ptr[0], py - self.last_ptr[1])
        self.last_ptr = (px, py)
        over, region = self.hit(px, py)

        # needs drift slowly over time
        self.save['fullness'] = max(0.0, self.save['fullness'] - TICK_MS / 1000 / 90)

        if now >= self.next_blink:
            self.blink_until = now + 0.14
            self.next_blink = now + random.uniform(2, 5.5)
            if random.random() < 0.2:      # sometimes a double-blink
                self.next_blink = now + 0.3

        if self.action and now >= self.action_end:
            then, self.action = self.action_then, None
            if then:
                then()

        self.update_petting(over, region, moved)
        self.update_hunt(px, py)
        self.update_gaze(px, py)

        st = self.state
        if st == 'held':
            self.x, self.y = px - self.grab_dx, py - self.grab_dy
            if not self.held_complained and now - self.held_since > 5:
                self.held_complained = True
                self.say('held_long')
        elif st == 'air':
            self.update_air()
        elif st in ('walk', 'chase') and not self.action:
            self.update_walk()
        elif st == 'sleep':
            if now >= self.next_z:
                self.next_z = now + 1.3
                self.emit('z', spread=6, dx=14 * sprites.SCALE, vy=-0.9, life=2.0)
        elif st == 'sit' and not self.action and now >= self.next_idle:
            self.choose_idle()

        self.update_toys(now)
        self.draw()
        self.update_particles()
        if self.bubble_item is not None:
            if now > self.bubble_until:
                self.canvas.itemconfig(self.bubble_item, state='hidden')
            else:
                self.position_bubble()
        self.place()

        if now - self.last_save > 60:
            self.write_save()

    # ------------------------------------------------------------ behaviours
    def update_petting(self, over, region, moved):
        now = self.now
        can_pet = self.state in ('sit', 'walk', 'pet', 'sleep', 'chase') and now > self.pet_cooldown \
            and self.action not in ('swat', 'eat', 'crouch')
        if over and can_pet and self.press is None:
            self.stroke = self.stroke * 0.85 + moved
        else:
            self.stroke *= 0.7

        if self.state == 'sleep':
            petting = self.stroke > 20
            if petting and not self.sleep_pet:
                self.sound.loop('purr')
            elif not petting and self.sleep_pet:
                self.sound.stop()
            self.sleep_pet = petting
            if petting:
                self.touch()
                self.love(TICK_MS / 1000 * 0.3)
                if now > self.next_heart:
                    self.next_heart = now + 0.8
                    self.emit('heart', spread=20, vy=-0.8)
            return

        if self.state != 'pet' and self.stroke > 25 and can_pet:
            self.state = 'pet'
            self.action = None
            self.target_x = None
            self.pet_started = now
            self.belly_time = 0
            self.save['pets'] += 1
            self.sound.loop('purr')
        if self.state != 'pet':
            return

        self.touch()
        self.love(TICK_MS / 1000 * 0.5)
        if region == 'body':
            self.belly_time += TICK_MS / 1000
        if now > self.next_heart:
            self.next_heart = now + random.uniform(0.2, 0.45)
            self.emit('heart' if random.random() < 0.85 else 'note', spread=45)
        if now - self.pet_started > 3 and random.random() < 0.004 and now > self.bubble_until:
            self.say('happy')

        if self.belly_time > self.belly_limit:
            self.belly_time = 0
            self.belly_limit = random.uniform(2.5, 5)
            if random.random() < 0.5:   # the trap springs
                self.end_pet(content=False)
                self.facing = 1 if self.last_ptr[0] > self.cx else -1
                self.start_action('swat', 0.6, then=lambda: self.start_action('grump', 1.2))
                self.say('belly')
                self.sound.play('mrrp')
                self.pet_cooldown = now + 2
                return

        if self.stroke < 5:
            self.end_pet()

    def end_pet(self, content=True):
        self.sound.stop()
        self.state = 'sit'
        self.stroke = 0
        self.next_idle = self.now + random.uniform(4, 8)
        if content:
            self.start_action('content', 1.6)
            if self.now - self.pet_started > 2:
                self.emit('bigheart', spread=10, vy=-1.0, life=1.6)

    def update_hunt(self, px, py):
        """Fast cursor movement near the floor triggers the hunting instinct."""
        now = self.now
        if self.state not in ('sit', 'walk') or self.action or self.yarn or self.treat:
            self.hunt *= 0.9
            return
        vx, vy = velocity(self.ptr_hist, now)
        speed = math.hypot(vx, vy)
        near = abs(px - self.cx) < 420 and py > self.floor - 320 and not self.hit(px, py)[0]
        if near and speed > 22:
            self.hunt += 1
        else:
            self.hunt *= 0.96
        if self.hunt > 10 and now > self.hunt_cooldown:
            self.hunt = 0
            self.hunt_cooldown = now + random.uniform(18, 35)
            self.touch()
            self.state = 'sit'
            self.facing = 1 if px > self.cx else -1
            self.emit('bang', n=1, spread=0)
            target = px

            def pounce():
                dist = target - self.cx
                self.jump('pounce', max(-14, min(14, dist / 26)), -12.5)
            self.start_action('crouch', 0.9, then=pounce)

    def update_gaze(self, px, py):
        tx, ty = px, py
        toy = self.treat or (self.yarn if (self.now < self.playful_until or
                                             (self.yarn and self.now - self.yarn.last_moved < 1)) else None)
        if toy is not None and toy.alive:
            tx, ty = toy.cx, toy.y + toy.h / 2
        hx, hy = self.head_screen()
        dx, dy = tx - hx, ty - hy
        gx = 1 if dx > 50 else -1 if dx < -50 else 0
        gy = 1 if dy > 60 else -1 if dy < -45 else 0
        if self.action == 'look':
            gx, gy = self.look_gaze
        self.gaze = (gx, gy)

    def choose_idle(self):
        now = self.now
        self.next_idle = now + random.uniform(5, 12)
        idle_for = now - self.last_interaction
        hour = datetime.now().hour
        night = hour >= 23 or hour < 6
        if (idle_for > 150 or (night and idle_for > 60)) and random.random() < 0.5:
            return self.go_sleep()
        if self.save['fullness'] < 25 and random.random() < 0.35:
            self.start_action('beg', 1.4)
            self.say('hungry')
            self.sound.play('whine')
            return
        opts = [('walk', 34), ('groom', 12), ('yawn', 14 if night else 6), ('blep', 8),
                ('look', 10), ('rest', 18), ('chirp', 5)]
        choice = random.choices([o for o, _ in opts], [w for _, w in opts])[0]
        if choice == 'walk':
            self.wander()
        elif choice == 'groom':
            self.start_action('groom', random.uniform(2, 3.5))
        elif choice == 'yawn':
            self.start_action('yawn', 1.4)
        elif choice == 'blep':
            self.start_action('blep', random.uniform(3, 6))
        elif choice == 'look':
            self.look_gaze = (random.choice((-1, 1)), random.choice((-1, 0)))
            self.start_action('look', 2.2)
            if random.random() < 0.4:
                self.emit('question', spread=0)
        elif choice == 'chirp':
            self.start_action('meow', 0.6)
            self.say('click')
            self.sound.play('mrrp')

    def wander(self):
        for _ in range(10):
            tx = random.uniform(self.min_x, self.max_x)
            if 120 < abs(tx - self.x) < 600:
                break
        self.walk_to(tx + WIN_W / 2)

    def walk_to(self, center_x, purpose=None, speed=2.2, state='walk'):
        self.target_x = max(self.min_x, min(self.max_x, center_x - WIN_W / 2))
        self.purpose = purpose
        self.speed = speed
        self.state = state
        self.action = None

    def update_walk(self):
        if self.state == 'chase':
            if not self.chase_step():
                return
        if self.purpose == 'eat' and self.treat:
            self.target_x = max(self.min_x, min(self.max_x, self.treat.cx - WIN_W / 2))
        dx = self.target_x - self.x
        if abs(dx) <= self.speed:
            self.x = self.target_x
            self.arrive()
            return
        self.facing = 1 if dx > 0 else -1
        self.x += self.speed * self.facing
        self.walk_dist += self.speed

    def arrive(self):
        purpose, self.purpose = self.purpose, None
        if self.state == 'chase':
            return
        self.state = 'sit'
        self.next_idle = self.now + random.uniform(4, 10)
        if purpose == 'eat' and self.treat:
            if not self.treat.on_ground:      # wait for it to land
                self.purpose = 'eat'
                self.state = 'walk'
                return
            self.remove_toy(self.treat)
            self.sound.play('crunch')
            self.start_action('eat', 2.4, then=self.finish_eating)

    def finish_eating(self):
        self.save['fullness'] = min(100.0, self.save['fullness'] + 35)
        self.save['treats'] += 1
        self.love(3)
        self.say('yum')
        self.emit('heart', n=5, spread=50)
        self.start_action('content', 1.5)

    def go_sleep(self):
        self.state = 'sleep'
        self.action = None
        self.target_x = None
        self.sleep_pet = False
        self.next_z = self.now + 1

    def wake(self):
        self.sound.stop()
        self.state = 'sit'
        self.sleep_pet = False
        self.say('wake')
        self.start_action('yawn', 1.4, then=lambda: self.start_action('drowsy', 1.5))
        self.next_idle = self.now + 8

    # ------------------------------------------------------------ air / physics
    def jump(self, kind, vx, vy):
        self.state = 'air'
        self.air_kind = kind
        self.vx, self.vy = vx, vy
        self.action = None
        if vx:
            self.facing = 1 if vx > 0 else -1

    def update_air(self):
        self.vy += GRAVITY
        self.x += self.vx
        self.y += self.vy
        if self.x < self.min_x:
            self.x, self.vx = self.min_x, abs(self.vx) * 0.5
        elif self.x > self.max_x:
            self.x, self.vx = self.max_x, -abs(self.vx) * 0.5
        if self.y >= self.ground_y and self.vy > 0:
            impact = self.vy
            self.y = self.ground_y
            self.vx = self.vy = 0.0
            kind = self.air_kind
            self.state = 'sit'
            self.next_idle = self.now + random.uniform(3, 7)
            if impact > 5:
                self.squash_until = self.now + 0.16
            if kind == 'drop':
                self.emit('spark', n=3, spread=60, y=WIN_H - 20, vy=-0.6, life=0.8)
                self.root.after(500, self.greet)
            elif kind == 'thrown':
                if impact > 16:
                    self.say('land')
                    self.emit('spark', n=4, spread=60, y=WIN_H - 20, vy=-0.6, life=0.8)
            elif kind == 'pounce':
                if self.yarn and abs(self.yarn.cx - self.cx) < 30 * sprites.SCALE:
                    self.kick_yarn()
                elif not self.yarn:
                    self.start_action('content', 1.0)
                    if random.random() < 0.5:
                        self.say('hunt')
            if self.yarn and self.now < self.playful_until:
                self.state = 'chase'
            elif self.treat:
                self.walk_to(self.treat.cx, purpose='eat', speed=4)

    def greet(self):
        if self.greeted:
            return
        self.greeted = True
        last = self.save.get('last_seen') or 0
        hour = datetime.now().hour
        if last and time.time() - last > 6 * 3600:
            text = 'I missed you!'
        elif 5 <= hour < 12:
            text = 'good morning!'
        elif 12 <= hour < 18:
            text = 'hi hi!'
        elif 18 <= hour < 23:
            text = 'good evening~'
        else:
            text = "it's late... zzz"
        self.say(text, 3)
        self.sound.play('mew')
        self.start_action('meow', 0.6)

    # ------------------------------------------------------------ toys
    def update_toys(self, now):
        for toy in (self.yarn, self.treat):
            if toy and toy.alive:
                toy.step(now)
        if self.yarn and self.state == 'sit' and not self.action and now < self.playful_until:
            self.state = 'chase'
        if self.yarn and self.state == 'chase' and now >= self.playful_until:
            self.state = 'sit'
            self.say('bored')
            self.next_idle = now + 6

    def chase_step(self):
        """Run toward the yarn; swipe at it when close. Returns True to keep walking."""
        y = self.yarn
        if not y or not y.alive or self.now >= self.playful_until:
            self.state = 'sit'
            return False
        side = 1 if y.cx > self.cx else -1
        reach = self.cx + side * 14 * sprites.SCALE
        self.target_x = max(self.min_x, min(self.max_x, y.cx - side * 14 * sprites.SCALE - WIN_W / 2))
        self.speed = 4.5
        close = abs(y.cx - reach) < 9 * sprites.SCALE and y.bottom > self.floor - 60
        if close and self.now > self.next_swipe:
            self.facing = side
            self.next_swipe = self.now + 0.7
            if random.random() < 0.25 and y.on_ground:
                self.start_action('crouch', 0.6, then=lambda: self.jump('pounce', side * 3, -10))
            else:
                self.start_action('swipe', 0.35)
                self.kick_yarn()
            return False
        if abs(self.target_x - self.x) <= self.speed:   # in position, wait for it
            self.facing = side
            return False
        return True

    def kick_yarn(self):
        y = self.yarn
        if not y:
            return
        side = 1 if y.cx > self.cx else -1
        y.kick(side * random.uniform(5, 12), -random.uniform(5, 13))
        self.sound.play('pop')
        if random.random() < 0.3:
            self.emit('spark', spread=20, x=CAT_X0 + CAT_W // 2 + side * 17 * sprites.SCALE, y=WIN_H - 40, vy=-0.8, life=0.6)

    def spawn_toy(self, kind):
        px, py = self.root.winfo_pointerxy()
        if abs(px - self.cx) > 500 or py > self.floor - 30:
            px, py = self.cx + self.facing * 140, self.floor - 260
        px = max(self.left + 30, min(self.right - 30, px))
        toy = Toy(self, kind, px, min(py, self.floor - 30))
        self.touch()
        if self.state == 'sleep':
            self.wake()
        if kind == 'yarn':
            if self.yarn:
                self.remove_toy(self.yarn)
            self.yarn = toy
            self.playful_until = self.now + 40
            self.say('yarn')
            self.emit('bang', spread=0)
        else:
            if self.treat:
                self.remove_toy(self.treat)
            self.treat = toy
            self.say('treat')
            self.emit('bang', spread=0)
            self.sound.play('mew')
            if self.state in ('sit', 'walk', 'chase', 'pet'):
                if self.state == 'pet':
                    self.end_pet(content=False)
                self.walk_to(toy.cx, purpose='eat', speed=4.5)

    def on_toy_thrown(self, toy):
        if toy is self.yarn:
            self.playful_until = max(self.playful_until, self.now + 20)
            self.touch()
            if self.state == 'sleep':
                self.wake()

    def remove_toy(self, toy):
        if toy and toy.alive:
            toy.destroy()
        if toy is self.yarn:
            self.yarn = None
            if self.state == 'chase':
                self.state = 'sit'
        if toy is self.treat:
            self.treat = None

    # ------------------------------------------------------------ mouse
    def on_press(self, e):
        over, region = self.hit(e.x_root, e.y_root)
        if not over:          # clicked the speech bubble / a particle
            if self.bubble_item is not None:
                self.bubble_until = 0
            self.press = None
            return
        self.press = (e.x_root, e.y_root, region)

    def on_drag(self, e):
        if self.press is None or self.state == 'held':
            return
        if math.hypot(e.x_root - self.press[0], e.y_root - self.press[1]) > 6:
            self.pick_up(e)

    def pick_up(self, e):
        if self.click_job:
            self.root.after_cancel(self.click_job)
            self.click_job = None
        if self.state == 'pet':
            self.sound.stop()
        self.touch()
        self.state = 'held'
        self.action = None
        self.target_x = None
        self.held_since = self.now
        self.held_complained = False
        self.grab_dx = e.x_root - self.x
        self.grab_dy = e.y_root - self.y
        self.say('held', 1.5)
        self.sound.play('mew')

    def on_release(self, e):
        press, self.press = self.press, None
        if self.state == 'held':
            vx, vy = velocity(self.ptr_hist, time.monotonic())
            fast = math.hypot(vx, vy) > 14
            self.jump('thrown', max(-25, min(25, vx)), max(-25, min(25, vy)))
            if fast:
                self.say('thrown', 1.5)
            return
        if self.skip_release:
            self.skip_release = False
            return
        if press:
            region = press[2]
            self.click_job = self.root.after(240, lambda: self.on_click(region))

    def on_double(self, e):
        if self.click_job:
            self.root.after_cancel(self.click_job)
            self.click_job = None
        self.skip_release = True
        if not self.hit(e.x_root, e.y_root)[0] or self.state in ('air', 'held'):
            return
        # wait a moment: a third tap means "close" instead of "hop"
        self.click_job = self.root.after(260, self.hop)

    def on_triple(self, e):
        if self.click_job:
            self.root.after_cancel(self.click_job)
            self.click_job = None
        self.skip_release = True
        if self.hit(e.x_root, e.y_root)[0]:
            self.goodbye()

    def hop(self):
        self.click_job = None
        if self.state in ('air', 'held'):
            return
        self.touch()
        if self.state == 'sleep':
            self.wake()
            return
        if self.state == 'pet':
            self.end_pet(content=False)
        self.love(0.5)
        self.jump('hop', 0, -13)
        self.sound.play('mrrp')
        self.emit('spark', n=3, spread=50)
        if random.random() < 0.6:
            self.say('hop', 1.4)

    def on_click(self, region):
        self.click_job = None
        self.touch()
        if self.state == 'sleep':
            return self.wake()
        if self.state in ('air', 'held'):
            return
        self.love(0.3)
        if self.state in ('walk', 'chase'):
            self.state = 'sit'
            self.target_x = None
            self.next_idle = self.now + random.uniform(4, 8)
        if region == 'nose':
            self.start_action('boop', 0.9)
            self.say('boop', 1.4)
            self.sound.play('mew')
            self.emit('spark', n=2, spread=25)
            return
        self.start_action('meow', 0.6)
        if self.save['fullness'] < 25 and random.random() < 0.5:
            self.say('hungry')
            self.sound.play('whine')
        else:
            self.say('click')
            self.sound.play(random.choice(('mew', 'meow', 'mrrp')))
        if random.random() < 0.5:
            self.emit('note', spread=30)

    # ------------------------------------------------------------ menu
    def show_menu(self, e):
        self.touch()
        m = tk.Menu(self.root, tearoff=0)
        hearts = int(self.save['affection'] / 20 + 0.5)
        m.add_command(label=f'{self.name}   ' + '♥' * hearts + '♡' * (5 - hearts), state='disabled')
        full = self.save['fullness']
        mood = 'starving!' if full < 15 else 'hungry' if full < 35 else 'content' if full < 80 else 'stuffed'
        m.add_command(label=f'Tummy: {mood}', state='disabled')
        m.add_separator()
        m.add_command(label='Give a fish treat', command=lambda: self.spawn_toy('fish'))
        if self.yarn:
            m.add_command(label='Put the yarn away', command=lambda: self.remove_toy(self.yarn))
        else:
            m.add_command(label='Play with yarn', command=lambda: self.spawn_toy('yarn'))
        m.add_command(label='Come here!', command=self.come_here)
        if self.state == 'sleep':
            m.add_command(label='Wake up', command=self.wake)
        else:
            m.add_command(label='Nap time', command=self.go_sleep)
        m.add_separator()
        snd = tk.BooleanVar(value=self.sound.enabled)
        m.add_checkbutton(label='Sound', variable=snd, command=lambda: self.toggle_sound(snd.get()))
        m.add_command(label='Rename...', command=self.rename)
        m.add_separator()
        m.add_command(label='Goodbye', command=self.goodbye)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def come_here(self):
        px, _ = self.root.winfo_pointerxy()
        if self.state == 'sleep':
            self.wake()
        self.walk_to(px, speed=4)
        self.say('mrrp?', 1.2)

    def toggle_sound(self, on):
        self.save['sound'] = on
        self.sound.set_enabled(on)
        if on:
            self.sound.play('mew')

    def rename(self):
        name = simpledialog.askstring('Rename', "What's your cat's name?",
                                      initialvalue=self.name, parent=self.root)
        if name and name.strip():
            self.save['name'] = name.strip()[:20]
            self.say(f"I'm {self.save['name']}! ♥", 2.5)
            self.emit('heart', n=4)
            self.write_save()

    def goodbye(self):
        if self.quitting:
            return
        self.quitting = True
        self.sound.stop()
        for toy in (self.yarn, self.treat):
            self.remove_toy(toy)
        self.state = 'sit'
        self.say('bye', 1.2)
        self.sound.play('meow')
        self.start_action('wave', 1.0)
        self.write_save()
        self.root.after(1100, self.root.destroy)

    def write_save(self):
        self.last_save = self.now
        self.save['last_seen'] = time.time()
        try:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(SAVE_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.save, f, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------ drawing
    def tail(self, speed=1.7, amp=2.0):
        return round(amp * math.sin(self.now * speed))

    def compose(self):
        now, st, act = self.now, self.state, self.action
        p = dict(pose='sit', eyes='open', gaze=self.gaze, mouth='w', ears='up', blush=False,
                 tail=self.tail(), phase=0, paw=None, head_dy=0, crouch=False,
                 facing=self.facing, squash=0)
        affection = self.save['affection']

        if st == 'sleep':
            p.update(pose='sleep', eyes='closed', phase=int(now / 1.4) % 2, facing=1,
                     blush=self.sleep_pet, mouth='smile' if self.sleep_pet else 'w')
            return p
        if st == 'held':
            held = now - self.held_since
            vx, _ = velocity(self.ptr_hist, now)
            p.update(pose='dangle', facing=1, tail=max(-2, min(2, round(-vx / 4))) or self.tail(3, 1))
            if held < 1.8:
                p.update(eyes='small', mouth='o', ears='perk')
            else:
                p.update(eyes='half', mouth='flat', ears='back')
            return p
        if st == 'air':
            k = self.air_kind
            if k in ('drop', 'thrown'):
                p.update(pose='dangle', facing=1, eyes='small', mouth='o', ears='perk',
                         tail=self.tail(8, 2))
            elif k == 'pounce':
                p.update(pose='walk', phase=0, eyes='wide', mouth='smile', ears='perk',
                         squash=-1 if self.vy < 0 else 0)
            else:
                p.update(eyes='happy', mouth='smile', blush=True,
                         squash=-1 if self.vy < -4 else 0)
            return p
        if st in ('walk', 'chase'):
            p.update(pose='walk', phase=int(self.walk_dist / 7) % 4, tail=self.tail(4, 1.5))
            if st == 'chase':
                p.update(eyes='wide', ears='perk', mouth='smile', tail=self.tail(9, 2))
            if self.purpose == 'eat':
                p.update(eyes='wide', mouth='smile', ears='perk', blush=True)
        if st == 'pet':
            loving = now - self.pet_started > 4 and affection > 25 and int(now / 1.5) % 3 == 0
            p.update(eyes='heart' if loving else 'happy', mouth='smile', blush=True,
                     ears='back', tail=self.tail(1.1, 2))

        if act == 'groom':
            p.update(paw='left', eyes='closed', head_dy=1,
                     mouth='blep' if int(now * 5) % 2 else 'w')
        elif act == 'yawn':
            p.update(eyes='closed', mouth='yawn', ears='back')
        elif act == 'drowsy':
            p.update(eyes='half')
        elif act == 'blep':
            p.update(mouth='blep')
        elif act == 'look':
            p.update(ears='twitch' if int(now * 3) % 3 == 0 else 'up')
        elif act in ('meow', 'beg'):
            p.update(mouth='open', ears='perk', eyes='wide' if act == 'beg' else p['eyes'])
        elif act == 'content':
            p.update(eyes='happy', blush=True, mouth='w')
        elif act == 'boop':
            p.update(eyes='squeeze', mouth='o', blush=True)
        elif act == 'swat':
            p.update(paw='right', eyes='half', mouth='flat', ears='back')
        elif act == 'grump':
            p.update(eyes='half', mouth='flat', ears='back', tail=self.tail(6, 2))
        elif act == 'eat':
            p.update(head_dy=4, eyes='happy', blush=True,
                     mouth='open' if int(now * 5) % 2 else 'w')
        elif act == 'swipe':
            p.update(pose='sit', paw='right', eyes='wide', mouth='smile', ears='perk')
        elif act == 'crouch':
            p.update(pose='walk', crouch=True, eyes='wide', ears='perk', mouth='w',
                     tail=self.tail(14, 2), phase=1)
        elif act == 'wave':
            p.update(paw='left' if int(now * 4) % 2 else None, eyes='happy', mouth='smile', blush=True)

        if self.hunt > 4 and p['pose'] != 'sleep' and not act:
            p.update(eyes='wide', ears='perk')
        if now < self.blink_until and p['eyes'] in ('open', 'wide'):
            p['eyes'] = 'closed'
        if now < self.squash_until:
            p['squash'] = 1
        return p

    def draw(self):
        frame = None
        if self.action == 'eat':
            left = max(0.0, self.action_end - self.now) / 2.4
            frame = min(3, int((1 - left) * 4))
        if frame != self.food_frame:
            self.food_frame = frame
            if frame is None:
                self.canvas.itemconfig(self.food_item, state='hidden')
            else:
                self.canvas.itemconfig(self.food_item, image=self.food_photos[frame], state='normal')
                self.canvas.tag_raise(self.food_item, self.cat_item)
        p = self.compose()
        key = tuple(sorted(p.items()))
        if key == self.cur_key:
            return
        self.cur_key = key
        photo = self.photos.get(key)
        img, head = sprites.render(**p)
        if photo is None:
            photo = self.photos[key] = ImageTk.PhotoImage(img)
        self.cur_pil, self.head = img, head
        self.canvas.itemconfig(self.cat_item, image=photo)

    def update_particles(self):
        alive = []
        for pt in self.particles:
            if self.now >= pt['end']:
                self.canvas.delete(pt['item'])
                continue
            pt['x'] += pt['vx'] + math.sin(self.now * 4 + pt['seed']) * 0.5
            pt['y'] += pt['vy']
            if pt['kind'] == 'z':
                pt['x'] += 0.5
            self.canvas.coords(pt['item'], pt['x'], pt['y'])
            alive.append(pt)
        self.particles = alive


if __name__ == '__main__':
    os.chdir(HERE)
    Cat().root.mainloop()
