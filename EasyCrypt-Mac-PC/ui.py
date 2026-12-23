"""Aspetto di D Crypt su Mac e PC: colori, forme a D e controlli disegnati con la sola libreria standard.

Regola unica, come su Android: indaco («cipher») = testo cifrato, carta («paper») = testo leggibile.
"""
import base64
import functools
import math
import struct
import subprocess
import sys
import tkinter as tk
import tkinter.font
import zlib

MAC = sys.platform == 'darwin'
WINDOWS = sys.platform == 'win32'

LIGHT = dict(paper='#f1f3fb', raised='#ffffff', tonal='#dce1f6', ink='#161c45', soft='#585f87', danger='#b3264a',
             cipher='#3246ab', cipher_tonal='#4a5dc0', on_cipher='#ffffff', on_cipher_soft='#cdd5fa',
             danger_on_cipher='#ffc4d0', select='#b9c4f5', cipher_select='#7486e0')
DARK = dict(LIGHT, paper='#11142a', raised='#232950', tonal='#282e59', ink='#e9ecff', soft='#a2aad6', danger='#ff9db2',
            cipher='#3a4ebd', cipher_tonal='#4f62ce', select='#3b4aa0', cipher_select='#7d8fea')


def dark_mode():
    """Tema scelto nel sistema operativo."""
    try:
        if WINDOWS:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize') as key:
                return winreg.QueryValueEx(key, 'AppsUseLightTheme')[0] == 0
        if MAC:
            return subprocess.run(['defaults', 'read', '-g', 'AppleInterfaceStyle'],
                                  capture_output=True, text=True).stdout.strip() == 'Dark'
    except OSError:
        pass
    return False


def motion():
    """Falso se nel sistema le animazioni sono disattivate."""
    try:
        if WINDOWS:
            import ctypes
            enabled = ctypes.c_int(1)
            ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)  # SPI_GETCLIENTAREAANIMATION
            return bool(enabled.value)
        if MAC:
            return subprocess.run(['defaults', 'read', 'com.apple.universalaccess', 'reduceMotion'],
                                  capture_output=True, text=True).stdout.strip() != '1'
    except OSError:
        pass
    return True


def dark_title_bar(root, dark):
    if not WINDOWS:
        return
    try:
        import ctypes
        root.update_idletasks()
        value = ctypes.c_int(dark)
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), 4)  # DWMWA_USE_IMMERSIVE_DARK_MODE
    except (OSError, AttributeError):
        pass


def pick_font(root, *names):
    installed = set(tkinter.font.families(root))
    return next((name for name in names if name in installed), names[-1])


def lerp(start, end, fraction):
    return start + (end - start) * fraction


def rgb(color):
    return bytes.fromhex(color[1:])


# --- Immagini: tkinter non sfuma i bordi delle forme, quindi si creano PNG con trasparenza ---

def png(width, height, rows):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    raw = b''.join(b'\0' + row for row in rows)
    data = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b''))
    return tk.PhotoImage(data=base64.b64encode(data))


@functools.lru_cache(maxsize=256)
def d_shape(width, height, color, small, big):
    """Rettangolo con lo spigolo a sinistra e la curva a destra, come la D dell'icona."""
    solid = rgb(color)
    big = min(big, height / 2)

    def edge(y, radius):
        """Trasparenze dei pixel dal bordo verso l'interno, per la riga y."""
        distance = radius - min(y + .5, height - y - .5)
        if distance <= 0:
            return []
        return [max(0, min(1, radius + .5 - math.hypot(radius - x - .5, distance))) for x in range(math.ceil(radius))]

    def row(y):
        left, right = edge(y, small), edge(y, big)
        paint = lambda values: b''.join(solid + bytes([round(value * 255)]) for value in values)
        return paint(left) + (solid + b'\xff') * (width - len(left) - len(right)) + paint(reversed(right))

    return png(width, height, [row(y) for y in range(height)])


@functools.lru_cache(maxsize=128)
def lock(size, color, hole, opened=0.0, seal=None):
    """Lucchetto dell'icona nelle coordinate originali (512 × 512); con [seal] anche la D intorno."""
    left, top, side = (103, 98, 316) if seal else (140, 134, 212)
    angle = math.radians(-26 * opened)
    cos, sin = math.cos(angle), math.sin(angle)

    def at(x, y):
        if (x - 246.5) ** 2 + (y - 275) ** 2 <= 289 or (237 <= x <= 256 and 280 <= y <= 313):
            return hole
        if 175 <= x <= 318 and 232 <= y <= 333:
            dx, dy = max(193 - x, x - 300, 0), max(250 - y, y - 315, 0)
            if dx * dx + dy * dy <= 324:
                return color
        # L'arco ruota attorno alla gamba destra quando si apre.
        px, py = x - 287, y - 240 + 14 * opened
        px, py = px * cos - py * sin + 287, px * sin + py * cos + 240
        if py <= 222:
            if 28 <= math.hypot(px - 246.5, py - 222) <= 53:
                return color
        elif py <= 250 and 28 <= abs(px - 246.5) <= 53:
            return color
        if seal and 117 <= x <= 405 and 98 <= y <= 414:
            if x > 247:
                return seal if (x - 247) ** 2 + (y - 256) ** 2 <= 158 ** 2 else None
            dx, dy = max(145 - x, 0), max(126 - y, y - 386, 0)
            return seal if dx * dx + dy * dy <= 784 else None
        return None

    step, samples = side / size, (1 / 6, .5, 5 / 6)
    palette = {name: rgb(name) for name in (color, hole, seal) if name}
    rows = []
    for j in range(size):
        row = bytearray()
        for i in range(size):
            hits = [hit for a in samples for b in samples if (hit := at(left + (i + b) * step, top + (j + a) * step))]
            if hits:
                row += bytes(sum(palette[hit][c] for hit in hits) // len(hits) for c in range(3))
                row.append(len(hits) * 255 // 9)
            else:
                row += b'\0\0\0\0'
        rows.append(bytes(row))
    return png(size, size, rows)


class Glide:
    """Una sola animazione per volta da 0 a 1; se il movimento è disattivato arriva subito alla fine."""
    def __init__(self, widget):
        self.widget = widget
        self.job = None

    def run(self, millis, step, done=lambda: None):
        self.cancel()
        if not motion():
            step(1.0)
            return done()
        frames = max(1, millis // 16)

        def tick(frame):
            self.job = None
            step(1 - (1 - frame / frames) ** 3)
            if frame < frames:
                self.job = self.widget.after(16, tick, frame + 1)
            else:
                done()
        tick(1)

    def cancel(self):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None


class Control(tk.Label):
    """Base dei controlli cliccabili: anche da tastiera, con Tab, Spazio e Invio."""
    def __init__(self, parent, command, **options):
        super().__init__(parent, takefocus=True, cursor='hand2', borderwidth=0, highlightthickness=2, padx=0, pady=0, **options)
        self.command = command
        self.enabled = True
        self.hover = False
        self.bind('<Button-1>', lambda event: self.press())
        self.bind('<space>', lambda event: self.press())
        self.bind('<Return>', lambda event: self.press())
        self.bind('<Enter>', lambda event: self.over(True))
        self.bind('<Leave>', lambda event: self.over(False))

    def over(self, inside):
        self.hover = inside
        self.draw()

    def press(self):
        if self.enabled:
            self.command()
        return 'break'

    def configure(self, cnf=None, **options):
        # Lo stato «disabled» di tkinter retina le immagini: qui si schiarisce il colore.
        if 'state' in options:
            self.enabled = options.pop('state') != 'disabled'
            super().configure(takefocus=self.enabled, cursor='hand2' if self.enabled else 'arrow')
            self.draw()
        if cnf or options:
            return super().configure(cnf, **options)

    def draw(self):
        pass


def blend(over, under, amount):
    return '#' + bytes(round(lerp(b, a, amount)) for a, b in zip(rgb(over), rgb(under))).hex()


class Pill(Control):
    """Pulsante a forma di D."""
    def __init__(self, parent, text, command, font, scale):
        super().__init__(parent, command, text=text, font=font, compound='center')
        self.font = tkinter.font.Font(font=font)
        self.scale = scale
        self.colors = None

    def paint(self, fill, content, under):
        self.colors = fill, content, under
        self.draw()

    def draw(self):
        if not self.colors:
            return
        fill, content, under = self.colors
        if not self.enabled:
            fill, content = blend(fill, under, .45), blend(content, under, .6)
        elif self.hover:
            fill = blend(content, fill, .12)
        px = self.scale
        width = self.font.measure(self.cget('text')) + px(40)
        self.image = d_shape(width, px(40), fill, px(9), px(20))
        super().configure(image=self.image, foreground=content, background=under,
                          highlightbackground=under, highlightcolor=content)

    def relabel(self, text):
        super().configure(text=text)
        self.draw()


class Toggle(Control):
    """Interruttore legato a una BooleanVar."""
    def __init__(self, parent, text, variable, command, font, scale):
        super().__init__(parent, self.flip, text='  ' + text, font=font, compound='left', anchor='w', justify='left')
        self.variable = variable
        self.changed = command
        self.scale = scale
        self.colors = None
        variable.trace_add('write', lambda *_: self.draw())

    def flip(self):
        self.variable.set(not self.variable.get())
        self.changed()

    def paint(self, on, on_knob, off, off_knob, content, under):
        self.colors = on, on_knob, off, off_knob, content, under
        self.draw()

    def draw(self):
        if not self.colors:
            return
        on, on_knob, off, off_knob, content, under = self.colors
        active = self.variable.get()
        self.image = switch_image(self.scale(42), self.scale(24), on if active else off, on_knob if active else off_knob, active)
        super().configure(image=self.image, foreground=content, background=under,
                          highlightbackground=under, highlightcolor=content)


@functools.lru_cache(maxsize=32)
def switch_image(width, height, track, knob, on):
    colors = rgb(track), rgb(knob)
    radius = height / 2
    center = width - radius if on else radius
    rows = []
    for y in range(height):
        row = b''
        for x in range(width):
            nearest = min(max(x + .5, radius), width - radius)
            alpha = max(0, min(1, radius + .5 - math.hypot(x + .5 - nearest, y + .5 - radius)))
            dot = max(0, min(1, radius * .7 + .5 - math.hypot(x + .5 - center, y + .5 - radius)))
            row += bytes(round(lerp(a, b, dot)) for a, b in zip(*colors)) + bytes([round(alpha * 255)])
        rows.append(row)
    return png(width, height, rows)


class ModeSwitch(tk.Canvas):
    """Cifra / Decifra, con un cursore a forma di D che scorre. Frecce o Spazio da tastiera."""
    def __init__(self, parent, labels, command, font, scale):
        self.px = scale
        self.names = labels
        measure = tkinter.font.Font(font=font).measure
        self.widths = [measure(label) + scale(66) for label in labels]
        self.high = scale(48)
        super().__init__(parent, width=sum(self.widths) + scale(10), height=self.high, borderwidth=0, highlightthickness=0,
                         takefocus=True, cursor='hand2')
        self.label_font = font
        self.command = command
        self.position = 0.0
        self.glide = Glide(self)
        self.colors = None
        self.bind('<Button-1>', lambda event: self.command(event.x < self.widths[0] + scale(5)))
        self.bind('<Left>', lambda event: self.command(True))
        self.bind('<Right>', lambda event: self.command(False))
        self.bind('<space>', lambda event: self.command(self.position > .5))
        self.focused = False
        self.bind('<FocusIn>', lambda event: self.focus_ring(True))
        self.bind('<FocusOut>', lambda event: self.focus_ring(False))

    def move(self, encrypt):
        start, end = self.position, 0.0 if encrypt else 1.0
        if start != end:
            self.glide.run(260, lambda fraction: self.show(lerp(start, end, fraction)))

    def show(self, position):
        self.position = position
        self.draw()

    def focus_ring(self, focused):
        self.focused = focused
        self.draw()

    def paint(self, palette, upper, lower):
        """Il selettore può stare a cavallo del bordo del blocco: metà sopra e metà sotto hanno il loro colore."""
        self.colors = palette
        self.lower = lower
        self.configure(background=upper)
        self.draw()

    def draw(self):
        if not self.colors:
            return
        palette, px, inset = self.colors, self.px, self.px(5)
        self.delete('all')
        self.images = [d_shape(sum(self.widths) + 2 * inset, self.high, palette['raised'], px(12), self.high / 2),
                       d_shape(round(lerp(*self.widths, self.position)), self.high - 2 * inset, palette['cipher'], px(9), self.high / 2)]
        self.create_rectangle(0, self.high // 2, sum(self.widths) + 2 * inset, self.high, fill=self.lower, width=0)
        self.create_image(0, 0, image=self.images[0], anchor='nw')
        self.create_image(inset + self.widths[0] * self.position, inset, image=self.images[1], anchor='nw')
        x = inset
        for index, label in enumerate(self.names):
            chosen = (self.position > .5) == bool(index)
            content, behind = (palette['on_cipher'], palette['cipher']) if chosen else (palette['soft'], palette['raised'])
            glyph = lock(px(26), content, behind, float(index))
            self.images.append(glyph)
            self.create_image(x + px(12), self.high // 2, image=glyph, anchor='w')
            text = self.create_text(x + px(42), self.high // 2, text=label, font=self.label_font, fill=content, anchor='w')
            if chosen and self.focused:
                left, _, right, bottom = self.bbox(text)
                self.create_line(left, bottom, right, bottom, fill=content, width=px(2))
            x += self.widths[index]


class Scroll(tk.Canvas):
    """Barra di scorrimento sottile, visibile solo quando serve."""
    def __init__(self, parent, text, scale):
        super().__init__(parent, width=scale(6), borderwidth=0, highlightthickness=0)
        self.text = text
        self.range = (0.0, 1.0)
        self.color = '#000000'
        text.configure(yscrollcommand=self.set)
        self.bind('<Button-1>', self.drag)
        self.bind('<B1-Motion>', self.drag)
        self.bind('<Configure>', lambda event: self.draw())

    def set(self, first, last):
        self.range = float(first), float(last)
        self.draw()

    def paint(self, color, under):
        self.color = color
        self.configure(background=under)
        self.draw()

    def draw(self):
        self.delete('all')
        first, last = self.range
        if last - first < 1:
            height = self.winfo_height()
            self.create_rectangle(0, first * height, self.winfo_width(), last * height, fill=self.color, width=0)

    def drag(self, event):
        first, last = self.range
        self.text.yview_moveto(event.y / max(1, self.winfo_height()) - (last - first) / 2)


class Block(tk.Canvas):
    """Sfondo carta con il blocco indaco a forma di D, che scorre da un lato all'altro."""
    def __init__(self, parent, scale):
        super().__init__(parent, borderwidth=0, highlightthickness=0)
        self.radius = scale(96)
        self.box = (0, 0, 0, 0)
        self.color = '#000000'
        self.square = [self.create_rectangle(0, 0, 0, 0, width=0) for _ in range(2)]
        self.corners = [self.create_image(0, 0, anchor='nw') for _ in range(2)]

    def paint(self, palette):
        self.color = palette['cipher']
        self.configure(background=palette['paper'])
        for item in self.square:
            self.itemconfigure(item, fill=self.color)
        # Le due curve si ritagliano da una D alta due raggi.
        r = self.radius
        whole = d_shape(r, 2 * r, self.color, 0, r)
        self.images = []
        for item, top in zip(self.corners, (0, r)):
            half = tk.PhotoImage(width=r, height=r)
            half.tk.call(half, 'copy', whole, '-from', 0, top, r, top + r)
            self.images.append(half)
            self.itemconfigure(item, image=half)
        self.place_block(*self.box)

    def place_block(self, left, top, right, bottom):
        self.box = left, top, right, bottom
        r = self.radius
        self.coords(self.square[0], left, top, right - r, bottom)
        self.coords(self.square[1], right - r, top + r, right, bottom - r)
        self.coords(self.corners[0], right - r, top)
        self.coords(self.corners[1], right - r, bottom - r)

    def under(self, x, y):
        """Vero se il punto cade sull'indaco."""
        left, top, right, bottom = self.box
        return left <= x < right and top <= y < bottom
