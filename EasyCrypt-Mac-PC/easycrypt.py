#!/usr/bin/env python3
"""EasyCrypt per Mac e PC: una finestra per cifrare e decifrare testi.

Stessa cifratura di EasyCrypt (Android) e della web app EasyCrypt. Serve solo Python con tkinter.
"""
import os
import random
import string
import subprocess
import sys
import tkinter as tk
import tkinter.font
import tkinter.messagebox
import uuid

import easycrypt_core
import hotkeys
import password_store
import startup
import tray
import ui

NOISE = string.ascii_letters + string.digits + '+/'
MAC = sys.platform == 'darwin'
UTF8 = dict(os.environ, LANG='en_US.UTF-8')  # pbcopy e pbpaste scambiano il testo in UTF-8


def resource(name):
    """Percorso di un file accanto al programma (anche dentro l'app creata con PyInstaller)."""
    return os.path.join(getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__))), name)


class App:
    def __init__(self, root):
        self.root = root
        self.result = ''
        self.pending = None
        self.tray_ready = False
        self.tray_starting = False
        self.hide_when_ready = False
        self.closing = False
        self.tray = tray.Tray(resource("icon.png"), resource("icon.ico"))

        root.title('D Crypt')
        # Su Windows i pixel seguono la scala dello schermo; su Mac ci pensa il sistema.
        zoom = 1 if MAC else root.winfo_fpixels('1i') / 96
        self.px = px = lambda value: round(value * zoom)
        root.geometry(f'{px(980)}x{px(700)}')
        root.minsize(px(460), px(700))
        try:
            self.icon = tk.PhotoImage(file=resource('icon.png'))
            root.iconphoto(True, self.icon)
        except tk.TclError:
            self.icon = None

        family = ui.pick_font(root, 'Segoe UI Variable Text', 'Segoe UI', 'Helvetica Neue')
        display = ui.pick_font(root, 'Segoe UI Variable Display', 'Segoe UI', 'Helvetica Neue')
        mono = ui.pick_font(root, 'Cascadia Mono', 'Menlo', 'Consolas', 'Courier')
        size = 13 if MAC else 10
        self.fonts = dict(body=(family, size), strong=(family, size + 1, 'bold'), title=(display, size + 10, 'bold'),
                          brand=(display, size + 5, 'bold'), clear=(display, size + 7), cipher=(mono, size + 2))
        self.palette = ui.LIGHT
        self.dark = None

        # Ogni conversazione è un dizionario con id, nome e password; quella aperta è sempre nell'elenco.
        saved, opened = password_store.load_conversations()
        self.conversations = [dict(id=key, name=name, password=password_store.load(key)) for key, name in saved]
        self.current = next((item for item in self.conversations if item['id'] == opened), None) \
            or (self.conversations[0] if self.conversations else self.add_conversation())
        self.name = tk.StringVar(value=self.current['name'])
        self.password = tk.StringVar(value=self.current['password'])
        self.remember = tk.BooleanVar(value=any(item['password'] for item in self.conversations))
        self.visible = tk.BooleanVar(value=False)
        self.encrypt = tk.BooleanVar(value=True)
        self.on_top = tk.BooleanVar(value=False)
        self.at_login = tk.BooleanVar(value=False)
        self.busy = False
        self.asked_permission = False
        self.position = 0.0  # 0 il risultato è cifrato, 1 è cifrato il testo di partenza
        self.settings_open = False
        self.failed = False
        self.wide = True
        self.travelling = False
        self.action_place = (0, 0, px(300))
        self.status_kind = 'soft'
        self.field_width = px(300)
        self.name_width = px(200)

        self.block = ui.Block(root, px)
        self.block.place(x=0, y=0, relwidth=1, relheight=1)
        self.slide = ui.Glide(self.block)
        self.reveal = ui.Glide(self.block)
        self.travel = ui.Glide(self.block)
        self.build_editor()
        self.build_settings()
        self.shortcuts = hotkeys.available and hotkeys.start(root, self.hotkey)
        self.shortcut_text.configure(text=self.shortcut_help())

        self.password.trace_add('write', lambda *_: self.password_changed())
        self.name.trace_add('write', lambda *_: self.name_changed())
        self.input.bind('<<Modified>>', self.modified)
        self.input.bind('<<Paste>>', self.pasted)
        self.block.bind('<Configure>', lambda event: self.arrange())
        self.sheet.bind('<Configure>', lambda event: self.arrange_settings())
        root.bind('<FocusIn>', self.follow_theme, add='+')
        root.bind('<Escape>', lambda event: self.close_settings())
        self.follow_theme()
        self.set_mode()
        if self.password.get():
            self.input.focus_set()
        else:
            root.after(300, self.open_settings)
        root.protocol('WM_DELETE_WINDOW', self.close_window)
        root.bind('<Unmap>', self.minimized, add='+')
        if MAC:
            root.createcommand('tk::mac::Quit', self.quit)
            root.createcommand('tk::mac::ReopenApplication', self.show_window)
        self.start_tray()
        self.poll_tray()

    # --- Costruzione ---

    def build_editor(self):
        px, fonts, block = self.px, self.fonts, self.block
        pill = lambda text, command: ui.Pill(block, text, command, fonts['strong'], px)
        self.seal = tk.Label(block, borderwidth=0)
        self.brand = ui.Control(block, self.choose_conversation, font=fonts['brand'], anchor='w')
        self.menu = tk.Menu(self.root, tearoff=False, font=fonts['body'], relief='flat', borderwidth=0)
        self.input = self.text_box(fonts['clear'])
        self.hint = tk.Label(block, font=fonts['clear'], borderwidth=0, anchor='nw', justify='left', cursor='xterm')
        self.hint.bind('<Button-1>', lambda event: self.input.focus_set())
        self.paste_button = pill('Incolla', self.paste)
        self.clear_button = pill('Svuota', self.clear)
        self.modes = ui.ModeSwitch(block, ('Cifra', 'Decifra'), self.choose_mode, fonts['strong'], px)
        self.settings_button = pill('Impostazioni', self.open_settings)
        self.output = self.text_box(fonts['cipher'])
        self.output.configure(state='disabled')
        self.message = tk.Label(block, font=fonts['strong'][:2], borderwidth=0, anchor='nw', justify='left')
        self.copy_button = pill('Copia', self.copy)
        self.copy_button.configure(state='disabled')
        self.fix_button = pill('Imposta la password', self.open_settings)
        self.status = tk.Label(block, font=fonts['body'], borderwidth=0, anchor='w', justify='left')

    def text_box(self, font):
        text = tk.Text(self.block, height=2, width=10, wrap='word', font=font, undo=True, relief='flat', borderwidth=0,
                       highlightthickness=0, padx=0, pady=0, spacing2=self.px(3), spacing3=self.px(3))
        text.scroll = ui.Scroll(self.block, text, self.px)
        return text

    def build_settings(self):
        px, fonts = self.px, self.fonts
        self.sheet = ui.Block(self.root, px)
        left = self.password_side = tk.Frame(self.sheet)
        self.password_seal = tk.Label(left, borderwidth=0)
        self.password_title = tk.Label(left, font=fonts['title'], borderwidth=0, anchor='w')
        self.password_note = tk.Label(left, font=fonts['body'], borderwidth=0, anchor='w', justify='left',
                                      text='Vale solo per questa conversazione: chi riceve i messaggi deve usare la stessa. '
                                           'Resta su questo computer.')
        entry = lambda field, variable, **options: tk.Entry(field, textvariable=variable, font=fonts['strong'][:2], relief='flat',
                                                            borderwidth=0, highlightthickness=0, **options)
        self.name_label = tk.Label(left, text='Conversazione', font=fonts['body'], borderwidth=0, anchor='w')
        self.name_field = tk.Label(left, borderwidth=0)
        self.name_entry = entry(self.name_field, self.name)
        self.name_entry.bind('<Return>', lambda event: self.password_entry.focus_set())
        self.password_label = tk.Label(left, text='Password', font=fonts['body'], borderwidth=0, anchor='w')
        self.password_field = tk.Label(left, borderwidth=0)
        self.password_entry = entry(self.password_field, self.password, show='•')
        self.password_entry.bind('<Return>', lambda event: self.close_settings())
        self.show_toggle = ui.Toggle(left, 'Mostra', self.visible, self.toggle_visible, fonts['body'], px)
        self.remember_toggle = ui.Toggle(left, 'Ricorda su questo computer', self.remember, self.store_passwords, fonts['body'], px)
        self.password_buttons = tk.Frame(left)
        self.done_button = ui.Pill(self.password_buttons, 'Torna al testo', self.close_settings, fonts['strong'], px)
        self.remove_button = ui.Pill(self.password_buttons, 'Elimina', self.remove_conversation, fonts['strong'], px)
        self.password_seal.pack(anchor='w')
        self.password_title.pack(anchor='w', fill='x', pady=(px(10), 0))
        self.password_note.pack(anchor='w', fill='x', pady=(px(2), px(12)))
        self.name_label.pack(anchor='w')
        self.name_field.pack(anchor='w', fill='x', pady=(px(2), px(8)))
        self.password_label.pack(anchor='w')
        self.password_field.pack(anchor='w', fill='x', pady=(px(2), 0))
        self.show_toggle.pack(anchor='w', pady=(px(10), 0))
        if password_store.available():
            self.remember_toggle.pack(anchor='w', pady=(px(4), 0))
        self.password_buttons.pack(anchor='w', pady=(px(14), 0))
        self.done_button.pack(side='left')
        self.remove_button.pack(side='left', padx=(px(8), 0))

        right = self.options_side = tk.Frame(self.sheet)
        self.options = [ui.Toggle(right, 'Finestra sempre in primo piano', self.on_top,
                                  lambda: self.root.attributes('-topmost', self.on_top.get()), fonts['body'], px)]
        if startup.available():
            try:
                self.at_login.set(startup.enabled())
            except OSError:
                pass
            self.options.append(ui.Toggle(right, 'Avvia D Crypt all’accesso al computer', self.at_login,
                                          self.toggle_startup, fonts['body'], px))
        self.settings_status = tk.Label(right, font=fonts['body'], borderwidth=0, anchor='w', justify='left')
        self.shortcut_title = tk.Label(right, text='Da qualsiasi programma', font=fonts['brand'], borderwidth=0, anchor='w')
        self.shortcut_text = tk.Label(right, font=fonts['body'], borderwidth=0, anchor='w', justify='left')
        self.background_title = tk.Label(right, text='In background', font=fonts['brand'], borderwidth=0, anchor='w')
        self.background_text = tk.Label(right, font=fonts['body'], borderwidth=0, anchor='w', justify='left',
                                        text='Chiudendo la finestra D Crypt resta attivo e le scorciatoie continuano a funzionare.')
        self.background_buttons = tk.Frame(right)
        self.hide_button = ui.Pill(self.background_buttons, 'Nascondi nella barra dei menu' if MAC else 'Minimizza nel tray',
                                   self.hide_window, fonts['strong'], px)
        self.hide_button.configure(state='disabled')
        self.quit_button = ui.Pill(self.background_buttons, 'Esci', self.quit, fonts['strong'], px)
        for toggle in self.options:
            toggle.pack(anchor='w', pady=(0, px(6)))
        self.settings_status.pack(anchor='w', fill='x')
        self.shortcut_title.pack(anchor='w', pady=(px(8), px(4)))
        self.shortcut_text.pack(anchor='w', fill='x')
        self.background_title.pack(anchor='w', pady=(px(20), px(4)))
        self.background_text.pack(anchor='w', fill='x')
        self.background_buttons.pack(anchor='w', pady=(px(10), 0))
        self.hide_button.pack(side='left')
        self.quit_button.pack(side='left', padx=(px(8), 0))

    def shortcut_help(self):
        if self.shortcuts:
            return (f'Seleziona un testo e premi {hotkeys.LABELS[hotkeys.ENCRYPT]} per cifrarlo o '
                    f'{hotkeys.LABELS[hotkeys.DECRYPT]} per decifrarlo: viene sostituito sul posto. Si cifra per la '
                    'conversazione aperta; per decifrare si trova da sola quella giusta.')
        if hotkeys.available:
            return 'Scorciatoie non disponibili: sono già usate da un altro programma o da un’altra copia di D Crypt.'
        return 'Scorciatoie non disponibili su questo sistema.'

    # --- Disposizione e colori ---

    def arrange(self):
        """Affiancati se c'è spazio, altrimenti uno sopra l'altro come sul telefono."""
        px, block = self.px, self.block
        width, height = block.winfo_width(), block.winfo_height()
        if width < 10:
            return
        edge, bar, wide = px(28), px(44), width >= px(720)
        self.wide = wide
        self.move_block()
        seam = width // 2 if wide else round(height * .48)
        pane = (seam if wide else width) - 2 * edge
        modes = self.modes.winfo_reqheight()
        self.seal.place(x=edge, y=px(24), height=px(36), width=px(36))
        self.brand.place(x=edge + px(46), y=px(24), height=px(36))
        top = px(24) + px(36) + px(20)
        self.name_width = pane - px(46)
        if not wide:
            self.name_width -= self.clear_button.winfo_reqwidth() + self.settings_button.winfo_reqwidth() + px(16)
        self.show_conversation()
        if wide:
            self.modes.place(x=edge, y=height - edge - modes)
            input_bottom = height - edge - modes - px(20)
            self.clear_button.place(x=seam - edge, y=height - edge - modes // 2, anchor='e')
            self.settings_button.place(x=width - edge, y=px(42), anchor='e')
            left, output_top, output_bottom = seam + edge, top, height - edge - modes - px(20)
        else:
            self.modes.place(x=edge, y=seam - modes // 2)
            input_bottom = seam - modes // 2 - px(10)
            # La curva della D passa a destra del selettore: «Svuota» sta in alto con gli altri pulsanti.
            self.clear_button.place(x=width - edge - self.settings_button.winfo_reqwidth() - px(8), y=px(42), anchor='e')
            self.settings_button.place(x=width - edge, y=px(42), anchor='e')
            left, output_top, output_bottom = edge, seam + modes // 2 + px(16), height - edge - bar - px(12)
        self.place_text(self.input, edge, top, pane, input_bottom - top)
        self.hint.place(x=edge, y=top, width=pane)
        self.hint.configure(wraplength=pane)
        self.paste_button.place(x=edge - 2, y=top + px(72))
        self.place_text(self.output, left, output_top, pane, output_bottom - output_top)
        self.message.place(x=left, y=output_top, width=pane)
        self.message.configure(wraplength=pane)
        self.action_place = left, height - edge - bar // 2, pane
        self.show_input_state()
        self.show_output_state()
        if self.travelling:
            self.hide_texts()
        block.after_idle(self.paint)  # le posizioni nuove valgono dal prossimo giro

    def place_text(self, text, x, y, width, height):
        text.place(x=x, y=y, width=width - self.px(14), height=height)
        text.scroll.place(x=x + width - self.px(6), y=y, height=height)

    def move_block(self):
        """Oro dalla parte del testo cifrato; il raggio in più resta fuori dalla finestra."""
        width, height, radius = self.block.winfo_width(), self.block.winfo_height(), self.block.radius
        if self.wide:
            seam = width // 2
            self.block.place_block(ui.lerp(seam, 0, self.position), 0, ui.lerp(width + radius, seam, self.position), height)
        else:
            seam = round(height * .48)
            self.block.place_block(0, ui.lerp(seam, -radius, self.position), width, ui.lerp(height + radius, seam, self.position))

    def arrange_settings(self):
        px, sheet = self.px, self.sheet
        width, height, edge = sheet.winfo_width(), sheet.winfo_height(), px(28)
        if width < 10:
            return
        if width >= px(720):
            half = width // 2
            sheet.place_block(0, 0, half, height)
            self.password_seal.pack(anchor='w', before=self.password_title)
            self.password_note.pack(anchor='w', fill='x', pady=(px(2), px(12)), before=self.name_label)
            self.background_text.pack(anchor='w', fill='x', before=self.background_buttons)
            self.password_side.place(x=edge, y=height // 2, width=half - edge - px(64), anchor='w')
            self.options_side.place(x=half + edge, y=height // 2, width=half - 2 * edge, anchor='w')
            columns = half - edge - px(64), half - 2 * edge
        else:
            for widget in (self.password_seal, self.password_note, self.background_text):
                widget.pack_forget()  # in altezza serve lo spazio per tutte le opzioni
            self.root.update_idletasks()
            bottom = self.password_side.winfo_reqheight() + px(36)
            sheet.place_block(0, 0, width - px(16), bottom)
            self.password_side.place(x=edge, y=px(18), width=width - edge - px(64), anchor='nw')
            self.options_side.place(x=edge, y=bottom + px(16), width=width - 2 * edge, anchor='nw')
            columns = width - edge - px(64), width - 2 * edge
        self.password_note.configure(wraplength=columns[0])
        for label in (self.settings_status, self.shortcut_text, self.background_text):
            label.configure(wraplength=columns[1])
        self.field_width = columns[0]
        for entry in (self.name_entry, self.password_entry):
            entry.place(x=px(16), rely=.5, width=columns[0] - px(44), anchor='w')
            entry.after_idle(entry.xview_moveto, 0)
        self.paint_field()

    def paint_field(self):
        self.field_image = ui.d_shape(self.field_width, self.px(44), self.palette['cipher_tonal'], self.px(9), self.px(22))
        for field in (self.name_field, self.password_field):
            field.configure(image=self.field_image)

    def follow_theme(self, _event=None):
        dark = ui.dark_mode()
        if dark == self.dark:
            return
        self.dark = dark
        self.palette = ui.DARK if dark else ui.LIGHT
        ui.dark_title_bar(self.root, dark)
        self.paint_settings()
        self.paint()

    def paint(self):
        """Ogni elemento prende i colori di ciò che ha sotto, anche mentre il blocco si sposta."""
        p, block = self.palette, self.block
        block.paint(p) if block.color != p['cipher'] or block.cget('background') != p['paper'] else None

        def on(widget):
            return block.under(widget.winfo_x() + widget.winfo_width() / 2, widget.winfo_y() + widget.winfo_height() / 2)

        def label(widget, color, cipher_color):
            cipher = on(widget)
            widget.configure(background=p['cipher' if cipher else 'paper'], foreground=p[cipher_color if cipher else color])

        def pill(widget, main):
            if on(widget):
                colors = ('on_cipher', 'cipher', 'cipher') if main else ('cipher_tonal', 'on_cipher', 'cipher')
            else:
                colors = ('cipher', 'on_cipher', 'paper') if main else ('tonal', 'ink', 'paper')
            widget.paint(*(p[name] for name in colors))

        top = self.position > .5
        self.seal_image = ui.lock(self.px(36), p['cipher' if top else 'on_cipher'], p['on_cipher' if top else 'cipher'],
                                  round(self.position * 6) / 6, p['on_cipher' if top else 'cipher'])
        self.seal.configure(image=self.seal_image, background=p['cipher' if top else 'paper'])
        label(self.brand, 'ink', 'on_cipher')
        self.brand.configure(highlightbackground=self.brand.cget('background'), highlightcolor=self.brand.cget('foreground'))
        self.menu.configure(background=p['raised'], foreground=p['ink'], selectcolor=p['ink'],
                            activebackground=p['cipher'], activeforeground=p['on_cipher'])
        label(self.hint, 'soft', 'on_cipher_soft')
        label(self.message, 'danger' if self.failed else 'soft', 'danger_on_cipher' if self.failed else 'on_cipher_soft')
        label(self.status, self.status_kind, 'danger_on_cipher' if self.status_kind == 'danger' else 'on_cipher_soft')
        for text, cipher in ((self.input, top), (self.output, not top)):
            text.configure(background=p['cipher' if cipher else 'paper'], foreground=p['on_cipher' if cipher else 'ink'],
                           insertbackground=p['on_cipher' if cipher else 'ink'],
                           selectbackground=p['cipher_select' if cipher else 'select'],
                           selectforeground=p['on_cipher' if cipher else 'ink'])
            text.scroll.paint(p['on_cipher_soft' if cipher else 'soft'], p['cipher' if cipher else 'paper'])
        for widget in (self.copy_button, self.fix_button):
            pill(widget, True)
        for widget in (self.paste_button, self.clear_button, self.settings_button):
            pill(widget, False)
        x, y, height = self.modes.winfo_x() + 1, self.modes.winfo_y(), self.modes.winfo_height()
        self.modes.paint(p, *(p['cipher' if block.under(x, y + height * part) else 'paper'] for part in (.25, .75)))

    def paint_settings(self):
        p = self.palette
        self.sheet.paint(p)
        for widget in (self.password_side, self.password_buttons):
            widget.configure(background=p['cipher'])
        for widget in (self.options_side, self.background_buttons):
            widget.configure(background=p['paper'])
        self.password_title.configure(background=p['cipher'], foreground=p['on_cipher'])
        for text in (self.password_note, self.name_label, self.password_label):
            text.configure(background=p['cipher'], foreground=p['on_cipher_soft'])
        for field, entry in ((self.name_field, self.name_entry), (self.password_field, self.password_entry)):
            field.configure(background=p['cipher'])
            entry.configure(background=p['cipher_tonal'], foreground=p['on_cipher'], insertbackground=p['on_cipher'],
                            selectbackground=p['on_cipher'], selectforeground=p['cipher'])
        for toggle in (self.show_toggle, self.remember_toggle):
            toggle.paint(p['on_cipher'], p['cipher'], p['cipher_tonal'], p['on_cipher'], p['on_cipher'], p['cipher'])
        for toggle in self.options:
            toggle.paint(p['cipher'], p['on_cipher'], p['tonal'], p['soft'], p['ink'], p['paper'])
        for title in (self.shortcut_title, self.background_title):
            title.configure(background=p['paper'], foreground=p['ink'])
        for text in (self.shortcut_text, self.background_text, self.settings_status):
            text.configure(background=p['paper'], foreground=p['soft'])
        self.done_button.paint(p['on_cipher'], p['cipher'], p['cipher'])
        self.remove_button.paint(p['cipher_tonal'], p['on_cipher'], p['cipher'])
        self.hide_button.paint(p['tonal'], p['ink'], p['paper'])
        self.quit_button.paint(p['tonal'], p['ink'], p['paper'])
        self.show_password_state()

    def show_password_state(self):
        p, missing = self.palette, not self.current['password']
        self.password_title.configure(text='Password già usata' if self.twin() else
                                      'Manca la password' if missing else 'Password impostata')
        self.password_image = ui.lock(self.px(60), p['cipher'], p['on_cipher'], float(missing), p['on_cipher'])
        self.password_seal.configure(image=self.password_image, background=p['cipher'])

    def open_settings(self):
        if self.settings_open:
            return
        self.settings_open = True
        self.settings_status.configure(text='')
        self.sheet.place(relx=1, y=0, relwidth=1, relheight=1)
        tk.Misc.lift(self.sheet)
        # Una conversazione appena creata parte dal nome.
        entry = self.password_entry if self.current['password'] else self.name_entry
        entry.focus_set()
        entry.selection_range(0, 'end')
        self.slide.run(300, lambda fraction: self.sheet.place_configure(relx=1 - fraction))

    def close_settings(self):
        if not self.settings_open:
            return
        self.settings_open = False
        self.input.focus_set()
        self.slide.run(260, lambda fraction: self.sheet.place_configure(relx=fraction), self.sheet.place_forget)

    def start_tray(self):
        self.tray_starting = True
        try:
            self.tray.start()
        except Exception as error:
            self.tray_starting = False
            self.hide_when_ready = False
            self.tray.stop()
            self.set_status(f'Icona in background non disponibile: {error}', error=True)

    # --- Azioni ---

    def poll_tray(self):
        for action, detail in self.tray.poll():
            if self.closing:
                return
            if action == 'ready':
                self.tray_starting = False
                self.tray_ready = True
                self.hide_button.configure(state='normal')
                if self.hide_when_ready:
                    self.hide_when_ready = False
                    self.hide_window()
            elif action == 'error':
                self.tray_starting = False
                self.hide_when_ready = False
                self.tray_ready = False
                self.hide_button.configure(state='disabled')
                self.show_window()
                self.set_status(f'Icona in background non disponibile: {detail}', error=True)
            elif action == 'show':
                self.show_window()
            elif action == 'hide':
                self.hide_window()
            elif action == 'quit':
                self.quit()
        if not self.closing:
            self.root.after(60, self.poll_tray)

    def hide_window(self):
        if not self.tray_ready or self.closing:
            return
        self.root.withdraw()
        self.tray.set_window_visible(False)

    def show_window(self):
        if self.closing:
            return
        self.hide_when_ready = False
        self.tray.set_window_visible(True)
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def close_window(self):
        if self.closing:
            return
        if self.tray_ready:
            self.hide_window()
        elif sys.platform == 'win32':
            # La X non termina l'app, nemmeno durante l'avvio del tray.
            # Nasconde la finestra solo dopo la conferma dell'icona nativa.
            self.hide_when_ready = True
            if not self.tray_starting:
                self.tray.stop()
                self.start_tray()
        else:
            # Senza icona mantiene il comportamento delle altre piattaforme.
            self.quit()

    def minimized(self, event):
        if event.widget is self.root and self.root.state() == 'iconic':
            self.hide_window()

    def quit(self):
        if self.closing:
            return
        if self.busy:
            # Lascia terminare la sostituzione del testo e il ripristino degli appunti.
            self.root.after(100, self.quit)
            return
        self.closing = True
        self.tray.stop()
        if self.pending:
            self.root.after_cancel(self.pending)
        self.root.destroy()

    def toggle_startup(self):
        requested = self.at_login.get()
        try:
            startup.set_enabled(requested)
        except OSError as error:
            self.at_login.set(not requested)
            self.settings_status.configure(text=f'Impossibile modificare l’avvio automatico: {error}',
                                           foreground=self.palette['danger'])
        else:
            self.settings_status.configure(text='D Crypt si avvierà al prossimo accesso.' if requested
                                           else 'Avvio automatico disattivato.', foreground=self.palette['soft'])

    def toggle_visible(self):
        self.password_entry.configure(show='' if self.visible.get() else '•')

    # --- Conversazioni: ognuna ha la sua password ---

    def add_conversation(self):
        self.conversations.append(dict(id=uuid.uuid4().hex, name='Nuova conversazione', password=''))
        return self.conversations[-1]

    def open_conversation(self, conversation):
        self.current = None  # i campi cambiano senza riscrivere la conversazione che si lascia
        self.name.set(conversation['name'])
        self.password.set(conversation['password'])
        self.current = conversation
        self.store_conversations()
        self.show_conversation()
        self.show_password_state()
        self.schedule()

    def new_conversation(self):
        self.open_conversation(self.add_conversation())
        self.open_settings()

    def remove_conversation(self):
        gone = self.current
        if not tkinter.messagebox.askokcancel(
                f'Eliminare «{gone["name"]}»?', 'I messaggi di questa conversazione si potranno leggere solo reinserendo la '
                'password. Assicurati di conoscerla: D Crypt non può recuperarla.', icon='warning', default='cancel'):
            return
        self.conversations.remove(gone)
        password_store.forget(gone['id'])
        self.open_conversation(self.conversations[0] if self.conversations else self.add_conversation())
        self.close_settings()

    def choose_conversation(self):
        self.menu.delete(0, 'end')
        chosen = self.menu_choice = tk.StringVar(value=self.current['id'])
        for item in self.conversations:
            self.menu.add_radiobutton(label=item['name'], variable=chosen, value=item['id'],
                                      command=lambda item=item: self.open_conversation(item))
        self.menu.add_separator()
        self.menu.add_command(label='Nuova conversazione…', command=self.new_conversation)
        self.menu.tk_popup(self.brand.winfo_rootx(), self.brand.winfo_rooty() + self.brand.winfo_height())

    def show_conversation(self):
        measure, name = tkinter.font.Font(font=self.fonts['brand']).measure, self.current['name']
        while len(name) > 1 and measure(name + ' ▾') > self.name_width:
            name = name.rstrip('…')[:-1] + '…'
        self.brand.configure(text=name + ' ▾')

    def twin(self):
        """Un'altra conversazione con la password scritta nel campo: ognuna deve avere la sua."""
        password = self.password.get()
        return next((item for item in self.conversations
                     if item is not self.current and password and item['password'] == password), None)

    def name_changed(self):
        if self.current:
            self.current['name'] = self.name.get().strip() or 'Senza nome'
            self.store_conversations()
            self.show_conversation()

    def password_changed(self):
        if self.current:
            self.current['password'] = '' if self.twin() else self.password.get()
            self.store_password(self.current)
            self.show_password_state()
            self.schedule()

    def store_conversations(self):
        password_store.save_conversations([(item['id'], item['name']) for item in self.conversations], self.current['id'])

    def store_password(self, conversation):
        if self.remember.get():
            password_store.save(conversation['password'], conversation['id'])
        else:
            password_store.forget(conversation['id'])

    def store_passwords(self):
        for conversation in self.conversations:
            self.store_password(conversation)

    def candidates(self, encrypt):
        """Si cifra per la conversazione aperta; per decifrare si provano tutte, a partire da quella."""
        others = [] if encrypt else [item for item in self.conversations if item is not self.current]
        return [item for item in [self.current, *others] if item['password']]

    def choose_mode(self, encrypt):
        if encrypt == self.encrypt.get():
            return
        # Il messaggio segue il blocco: il risultato diventa il nuovo testo di partenza.
        swapped = self.result
        self.encrypt.set(encrypt)
        if swapped and (encrypt or not easycrypt_core.looks_encrypted(self.input.get('1.0', 'end-1c'))):
            self.input.delete('1.0', 'end')
            self.input.insert('1.0', swapped)
            self.input.edit_modified(False)
        self.set_mode()

    def set_mode(self):
        encrypt = self.encrypt.get()
        self.hint.configure(text='Scrivi il messaggio da cifrare' if encrypt else 'Incolla il testo cifrato')
        self.input.configure(font=self.fonts['clear' if encrypt else 'cipher'])
        self.output.configure(font=self.fonts['cipher' if encrypt else 'clear'])
        self.modes.move(encrypt)
        self.update()
        start, end = self.position, 0.0 if encrypt else 1.0
        if start == end:
            return

        def step(fraction):
            self.position = ui.lerp(start, end, fraction)
            self.move_block()
            self.paint()

        def done():
            self.travelling = False
            self.arrange()
            self.paint()
        # I riquadri di testo sono opachi: spariscono mentre il blocco passa e tornano con i nuovi colori.
        self.travelling = True
        self.hide_texts()
        self.travel.run(380, step, done)
        if self.root.focus_get() is not self.modes:
            self.input.focus_set()

    def hide_texts(self):
        for widget in (self.input, self.input.scroll, self.output, self.output.scroll, self.hint, self.message,
                       self.paste_button, self.status):
            widget.place_forget()

    def modified(self, _event=None):
        if self.input.edit_modified():
            self.input.edit_modified(False)
            self.show_input_state()
            self.schedule()

    def schedule(self):
        # Aggiorna poco dopo l'ultimo tasto, così scrivere resta fluido.
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(120, self.update)

    def update(self):
        self.pending = None
        text = self.input.get('1.0', 'end-1c')
        password, twin = self.current['password'], self.twin()
        if not text.strip():
            return self.show('', '')
        if twin:
            return self.show('', f'È già la password di «{twin["name"]}»: scegline un’altra.', error=True)
        if not password:
            return self.show('', 'Inserisci la password di questa conversazione per continuare.', error=True)
        try:
            if self.encrypt.get():
                self.show(easycrypt_core.encrypt(text, password), '')
            else:
                self.show(easycrypt_core.decrypt(text, password), '')
        except Exception:
            self.show('', 'Errore durante la cifratura.' if self.encrypt.get()
                      else 'La password di questa conversazione non decifra il testo: forse è di un’altra conversazione, '
                           'o è incompleto.', error=True)

    def show(self, text, message, error=False):
        first = bool(text) and not self.result
        self.result = text
        self.failed = error
        self.message.configure(text=message or ('Il testo cifrato apparirà qui.' if self.encrypt.get()
                                                else 'Il messaggio leggibile apparirà qui.'))
        self.fix_button.relabel('Controlla la password' if self.password.get() else 'Imposta la password')
        self.copy_button.configure(state='normal' if text else 'disabled')
        self.set_status('')
        self.reveal.cancel()
        # Mentre si scrive il testo cifrato cambia già da solo: l'effetto serve solo alla prima comparsa.
        if first:
            self.reveal.run(420, self.scramble)
        else:
            self.write_output(text)
        self.show_input_state()
        self.show_output_state()
        if self.travelling:
            self.hide_texts()
        self.block.after_idle(self.paint)

    def scramble(self, fraction):
        """Il testo emerge dal rumore, da sinistra a destra."""
        if fraction >= 1:
            return self.write_output(self.result)
        visible = self.result[:500]  # oltre la prima schermata l'effetto non si vede
        clear = int(len(visible) * fraction)
        self.write_output(visible[:clear] + ''.join(char if char.isspace() else random.choice(NOISE) for char in visible[clear:]))

    def write_output(self, text):
        self.output.configure(state='normal')
        self.output.delete('1.0', 'end')
        self.output.insert('1.0', text)
        self.output.configure(state='disabled')

    def show_input_state(self):
        empty = self.input.compare('end-1c', '==', '1.0')
        for widget in (self.hint, self.paste_button):
            tk.Misc.lift(widget, self.input) if empty else tk.Misc.lower(widget, self.input)
        self.clear_button.configure(state='disabled' if empty else 'normal')

    def show_output_state(self):
        if self.result:
            tk.Misc.lower(self.message, self.output)
        else:
            tk.Misc.lift(self.message, self.output)
        shown, hidden = (self.fix_button, self.copy_button) if self.failed else (self.copy_button, self.fix_button)
        left, y, pane = self.action_place
        hidden.place_forget()
        shown.place(x=left - 2, y=y, anchor='w')
        offset = shown.winfo_reqwidth() + self.px(14)
        self.status.place(x=left + offset, y=y, width=pane - offset, anchor='w')
        self.status.configure(wraplength=pane - offset)

    def set_status(self, message, error=False):
        self.status_kind = 'danger' if error else 'soft'
        cipher = self.status.cget('background') == self.palette['cipher']
        colors = ('on_cipher_soft', 'danger_on_cipher') if cipher else ('soft', 'danger')
        self.status.configure(text=message, foreground=self.palette[colors[error]])

    def load(self, text):
        """Mette un testo nel campo e sceglie da solo se va cifrato o decifrato."""
        self.input.delete('1.0', 'end')
        self.input.insert('1.0', text)
        self.input.edit_modified(False)
        self.encrypt.set(not easycrypt_core.looks_encrypted(text))
        self.set_mode()

    def clipboard(self):
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ''

    def paste(self):
        text = self.clipboard()
        if text:
            self.load(text)
        else:
            self.set_status('Negli appunti non c\'è testo.', error=True)

    def pasted(self, _event=None):
        # Incollando in un campo vuoto si riconosce il testo cifrato e si passa a "Decifra".
        text = self.clipboard()
        if text and not self.input.get('1.0', 'end-1c').strip():
            self.load(text)
            return 'break'
        return None

    def clear(self):
        self.input.delete('1.0', 'end')
        self.update()
        self.input.focus_set()

    # --- Scorciatoie: copia la selezione, la cifra o decifra e la incolla al suo posto ---

    def report(self, message, error=True):
        self.set_status(message, error)
        hotkeys.notify(message)

    def hotkey(self, action):
        if self.busy:
            return
        if not self.candidates(action == hotkeys.ENCRYPT):
            return self.report('Inserisci prima la password della conversazione in D Crypt.')
        if not hotkeys.can_send_keys():
            if not self.asked_permission:
                self.asked_permission = True
                hotkeys.open_permission_settings()
            return self.report('Consenti a D Crypt il controllo del computer in Impostazioni › Privacy e sicurezza › '
                               'Accessibilità, poi riprova.')
        self.busy = True
        self.wait_release(action, 50)

    def wait_release(self, action, tries):
        # Con i tasti della scorciatoia ancora premuti, «copia» diventerebbe un'altra combinazione.
        if hotkeys.modifiers_down() and tries > 0:
            self.root.after(30, self.wait_release, action, tries - 1)
            return
        saved = self.system_clipboard()
        self.set_clipboard('')
        hotkeys.send_copy()
        self.root.after(60, self.wait_copy, action, saved, 20)

    def wait_copy(self, action, saved, tries):
        text = self.system_clipboard()
        if not text:
            if tries > 0:
                self.root.after(50, self.wait_copy, action, saved, tries - 1)
            else:
                self.finish(saved, 'Nessun testo selezionato.')
            return
        encrypt = action == hotkeys.ENCRYPT
        for conversation in self.candidates(encrypt):
            try:
                password = conversation['password']
                result = easycrypt_core.encrypt(text, password) if encrypt else easycrypt_core.decrypt(text, password)
                break
            except Exception:
                continue
        else:
            return self.finish(saved, 'Errore durante la cifratura.' if encrypt
                               else 'Nessuna conversazione ha la password di questo testo, oppure il testo non è valido.')
        self.set_clipboard(result)
        hotkeys.send_paste()
        self.set_status(f'Testo {"cifrato" if encrypt else "decifrato"} con «{conversation["name"]}» e sostituito.')
        # Dopo l'incolla rimette negli appunti quello che c'era prima.
        self.root.after(500, self.finish, saved, None)

    def finish(self, saved, error):
        if saved:
            self.set_clipboard(saved)
        self.busy = False
        if error:
            self.report(error)

    def system_clipboard(self):
        # Su Mac tkinter, quando la finestra è in secondo piano, non vede ciò che copiano gli altri programmi:
        # si leggono gli appunti con il comando di sistema.
        if MAC:
            try:
                return subprocess.run(['pbpaste'], capture_output=True, env=UTF8).stdout.decode('utf-8', 'replace')
            except OSError:
                return ''
        return self.clipboard()

    def set_clipboard(self, text):
        if MAC:
            try:
                subprocess.run(['pbcopy'], input=text.encode('utf-8'), env=UTF8)
                return
            except OSError:
                pass
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.result)
        self.root.update()  # lascia il testo negli appunti anche dopo la chiusura
        self.copy_button.relabel('Copiato')
        self.root.after(1500, self.copy_button.relabel, 'Copia')


def main():
    if not tray.claim_single_instance():
        return
    if sys.platform == 'win32':
        try:  # testo nitido sugli schermi ad alta risoluzione
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
