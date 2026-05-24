"""
🍅 番茄钟 - Pomodoro Timer
A desktop Pomodoro timer built with Python/tkinter.
"""

import tkinter as tk
from tkinter import ttk
import winsound
import json
import os

# ─── Config ──────────────────────────────────────────────────────────────────
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           'pomodoro_config.json')
DEFAULT_CONFIG = {
    'work_time': 25,
    'short_break': 5,
    'long_break': 15,
    'pomodoros_before_long': 4,
    'always_on_top': False,
}
# ─── Color scheme ────────────────────────────────────────────────────────────
THEME = {
    'bg':         '#1A1A2E',
    'card':       '#16213E',
    'card_light': '#1F3056',
    'fg':         '#EAEAEA',
    'fg_dim':     '#8892A0',
    'accent':     '#E74C3C',
    'accent_bg':  '#3D1A1A',
    'success':    '#27AE60',
    'success_bg': '#1A3D2A',
    'warning':    '#F39C12',
    'warning_bg': '#3D2E1A',
    'ring_bg':    '#2A2A4A',
    'accent_dark':'#C0392B',
    'divider':    '#2A2A4A',
    'btn_hover':  '#2A2A4A',
}

# Constants
WINDOW_W, WINDOW_H = 440, 560
CANVAS_SIZE = 260
RING_RADIUS = 110
RING_WIDTH = 12
INNER_CIRCLE_OFFSET = 85
MAX_DOTS = 4
NOTIF_W, NOTIF_H = 300, 150
NOTIF_TIMEOUT_MS = 10000
SETTINGS_W, SETTINGS_H = 320, 330

PHASE_KEY = {
    'work': 'work_time',
    'short_break': 'short_break',
    'long_break': 'long_break',
}

# ─── PomodoroTimer App ───────────────────────────────────────────────────────
class PomodoroTimer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.config_data = self.load_config()

        self.state = 'idle'
        self.time_left = 0
        self.total_time = 0
        self.is_running = False
        self.pomodoro_count = 0
        self.session_count = 0
        self._timer_job = None
        self._blink_job = None
        self._notif_after = None
        self.show_blink = True

        self.setup_window()
        self.build_ui()
        self._reset_to_idle()

        self.bind('<space>', lambda e: self.toggle_start_pause())
        self.bind('<Escape>', lambda e: self.reset_timer())
        self.bind('<Return>', lambda e: self.toggle_start_pause())

    # ── Helpers ────────────────────────────────────────────────────────────────
    def _cancel_timers(self):
        if self._timer_job:
            self.after_cancel(self._timer_job)
            self._timer_job = None
        if self._blink_job:
            self.after_cancel(self._blink_job)
            self._blink_job = None

    @staticmethod
    def _center_window(win, w, h):
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        x = (sw - w) // 2
        y = (sh - h) // 2
        win.geometry(f'{w}x{h}+{x}+{y}')

    # ── Window setup ──────────────────────────────────────────────────────────
    def setup_window(self):
        self.title('🍅 番茄钟')
        self.configure(bg=THEME['bg'])
        self.resizable(False, False)
        self.attributes('-topmost', self.config_data.get('always_on_top', False))
        self._center_window(self, WINDOW_W, WINDOW_H)
        try:
            self.iconbitmap(default='')
        except Exception:
            pass

    # ── Build UI ──────────────────────────────────────────────────────────────
    def build_ui(self):
        self.configure(bg=THEME['bg'])
        top = tk.Frame(self, bg=THEME['bg'])
        top.pack(fill='x', padx=20, pady=(15, 0))

        tk.Label(top, text='🍅 番茄钟', font=('Microsoft YaHei UI', 14, 'bold'),
                 bg=THEME['bg'], fg=THEME['fg']).pack(side='left')

        self.settings_btn = tk.Label(top, text='⚙', font=('Segoe UI', 16),
                                      bg=THEME['bg'], fg=THEME['fg_dim'],
                                      cursor='hand2')
        self.settings_btn.pack(side='right')
        self.settings_btn.bind('<Button-1>', lambda e: self.open_settings())
        self.settings_btn.bind('<Enter>',
                               lambda e: self.settings_btn.configure(fg=THEME['fg']))
        self.settings_btn.bind('<Leave>',
                               lambda e: self.settings_btn.configure(fg=THEME['fg_dim']))

        canvas_frame = tk.Frame(self, bg=THEME['bg'])
        canvas_frame.pack(pady=(20, 0))

        self.cv = tk.Canvas(canvas_frame, width=CANVAS_SIZE,
                            height=CANVAS_SIZE, bg=THEME['bg'],
                            highlightthickness=0)
        self.cv.pack()

        c = CANVAS_SIZE // 2
        self.cv.create_arc(
            c - RING_RADIUS, c - RING_RADIUS,
            c + RING_RADIUS, c + RING_RADIUS,
            start=90, extent=360, style='arc',
            width=RING_WIDTH, outline=THEME['ring_bg']
        )
        self._progress_ring = self.cv.create_arc(
            c - RING_RADIUS, c - RING_RADIUS,
            c + RING_RADIUS, c + RING_RADIUS,
            start=90, extent=0, style='arc',
            width=RING_WIDTH, outline=THEME['fg_dim']
        )
        self.cv.create_oval(
            c - INNER_CIRCLE_OFFSET, c - INNER_CIRCLE_OFFSET,
            c + INNER_CIRCLE_OFFSET, c + INNER_CIRCLE_OFFSET,
            fill=THEME['card'], outline=''
        )
        self.time_text = self.cv.create_text(
            c, c - 12,
            text='25:00', font=('Segoe UI', 42, 'bold'),
            fill=THEME['fg']
        )
        self.state_text = self.cv.create_text(
            c, c + 30,
            text='准备就绪', font=('Microsoft YaHei UI', 11),
            fill=THEME['fg_dim']
        )

        count_frame = tk.Frame(self, bg=THEME['bg'])
        count_frame.pack(pady=(10, 0))
        self.count_label = tk.Label(count_frame, text='',
                                     font=('Segoe UI', 12),
                                     bg=THEME['bg'], fg=THEME['fg_dim'])
        self.count_label.pack()

        self.dot_frame = tk.Frame(self, bg=THEME['bg'])
        self.dot_frame.pack(pady=(5, 0))
        self.dots = []
        dot_container = tk.Frame(self.dot_frame, bg=THEME['bg'])
        dot_container.pack()
        for _ in range(MAX_DOTS):
            d = tk.Canvas(dot_container, width=12, height=12,
                          bg=THEME['bg'], highlightthickness=0)
            d.pack(side='left', padx=4)
            c_dot = d.create_oval(2, 2, 10, 10, fill=THEME['ring_bg'], outline='')
            self.dots.append((d, c_dot))

        btn_frame = tk.Frame(self, bg=THEME['bg'])
        btn_frame.pack(pady=(20, 0))
        self.start_btn = self._make_button(btn_frame, '▶  开始', THEME['success'],
                                           THEME['success_bg'], self.toggle_start_pause)
        self.start_btn.pack(side='left', padx=6)
        self.reset_btn = self._make_button(btn_frame, '↺  重置', THEME['fg_dim'],
                                           THEME['card'], self.reset_timer)
        self.reset_btn.pack(side='left', padx=6)
        self.skip_btn = self._make_button(btn_frame, '⏭  跳过', THEME['warning'],
                                          THEME['warning_bg'], self.skip_phase)
        self.skip_btn.pack(side='left', padx=6)

        progress_frame = tk.Frame(self, bg=THEME['bg'])
        progress_frame.pack(fill='x', padx=30, pady=(20, 0))
        self.progress_bar = ttk.Progressbar(
            progress_frame, length=360, mode='determinate',
            style='tomato.Horizontal.TProgressbar'
        )
        self.progress_bar.pack()

        style = ttk.Style()
        style.theme_use('clam')
        style.configure('tomato.Horizontal.TProgressbar',
                        background=THEME['accent'],
                        troughcolor=THEME['ring_bg'],
                        bordercolor=THEME['bg'],
                        lightcolor=THEME['accent'],
                        darkcolor=THEME['accent_dark'],
                        thickness=6)

        status_frame = tk.Frame(self, bg=THEME['bg'])
        status_frame.pack(fill='x', padx=20, pady=(12, 15), side='bottom')
        tk.Label(status_frame, text='␣ 空格 开始/暂停  |  ESC 重置',
                 font=('Microsoft YaHei UI', 9),
                 bg=THEME['bg'], fg=THEME['fg_dim']).pack()

    def _make_button(self, parent, text, fg, bg, command):
        btn = tk.Label(parent, text=text, font=('Microsoft YaHei UI', 11, 'bold'),
                       bg=bg, fg=fg, padx=20, pady=8, cursor='hand2')
        btn.bind('<Button-1>', lambda e: command())
        btn.bind('<Enter>', lambda e, b=btn: b.configure(bg=THEME['btn_hover']))
        btn.bind('<Leave>', lambda e, b=btn, c=bg: b.configure(bg=c))
        return btn

    # ── Timer logic ───────────────────────────────────────────────────────────
    def get_phase_duration(self):
        key = PHASE_KEY.get(self.state)
        return self.config_data[key] * 60 if key else 0

    def get_state_name(self):
        return {
            'idle': '准备就绪',
            'work': '专注时间',
            'short_break': '短休息',
            'long_break': '长休息',
        }.get(self.state, '')

    def _reset_to_idle(self):
        self._cancel_timers()
        self.state = 'idle'
        self.is_running = False
        self.time_left = self.config_data['work_time'] * 60
        self.total_time = self.time_left
        self.show_blink = True
        self._refresh_display()
        self.update_controls()
        self.update_dots()
        self.progress_bar['value'] = 0

    def start_work(self):
        self.state = 'work'
        self.time_left = self.config_data['work_time'] * 60
        self.total_time = self.time_left
        self.is_running = True
        self._refresh_display()
        self.update_controls()
        self.count_down()

    def start_break(self):
        if (self.pomodoro_count > 0
                and self.pomodoro_count % self.config_data['pomodoros_before_long'] == 0):
            self.state = 'long_break'
            self.time_left = self.config_data['long_break'] * 60
        else:
            self.state = 'short_break'
            self.time_left = self.config_data['short_break'] * 60
        self.total_time = self.time_left
        self.is_running = True
        self._refresh_display()
        self.update_controls()
        self.count_down()

    def count_down(self):
        if not self.is_running:
            return
        self.time_left -= 1
        self._tick_display()

        if self.time_left <= 0:
            self.on_time_up()
            return

        if self.time_left <= 5:
            if self._blink_job:
                self.after_cancel(self._blink_job)
            self.do_blink()
        elif self._blink_job:
            self.after_cancel(self._blink_job)
            self._blink_job = None
            self.show_blink = True
            self._update_time_color()

        self._timer_job = self.after(1000, self.count_down)

    def do_blink(self):
        if not self.is_running:
            return
        self.show_blink = not self.show_blink
        color = THEME['fg'] if self.show_blink else THEME['accent']
        self.cv.itemconfig(self.time_text, fill=color)
        self._blink_job = self.after(500, self.do_blink)

    def on_time_up(self):
        self.is_running = False

        if self.state == 'work':
            self.pomodoro_count += 1
            self.session_count += 1
            self.update_dots()

        if self.state == 'work':
            msg = '🍅 专注时间结束！该休息一下了。'
        else:
            msg = '⏰ 休息结束！开始新的专注吧！'

        self._show_notification(msg)

    def _show_notification(self, msg):
        notif = tk.Toplevel(self)
        notif.configure(bg=THEME['card'])
        notif.overrideredirect(True)
        notif.attributes('-topmost', True)
        self._center_window(notif, NOTIF_W, NOTIF_H)

        tk.Label(notif, text='⏰', font=('Segoe UI', 40),
                 bg=THEME['card'], fg=THEME['fg']).pack(pady=(15, 5))
        tk.Label(notif, text=msg, font=('Microsoft YaHei UI', 11),
                 bg=THEME['card'], fg=THEME['fg']).pack(pady=5)

        def close_notif(action=None):
            if self._notif_after:
                notif.after_cancel(self._notif_after)
                self._notif_after = None
            notif.destroy()
            if action == 'work':
                self.start_work()
            elif action == 'break':
                self.start_break()
            else:
                self._reset_to_idle()

        btn_frame = tk.Frame(notif, bg=THEME['card'])
        btn_frame.pack(pady=10)

        if self.state == 'work':
            b1 = tk.Label(btn_frame, text='▶  开始休息',
                          font=('Microsoft YaHei UI', 10, 'bold'),
                          bg=THEME['card'], fg=THEME['success'],
                          padx=15, pady=6, cursor='hand2')
            b1.pack(side='left', padx=5)
            b1.bind('<Button-1>', lambda e: close_notif('break'))

            b2 = tk.Label(btn_frame, text='↺  继续专注',
                          font=('Microsoft YaHei UI', 10),
                          bg=THEME['card'], fg=THEME['fg_dim'],
                          padx=15, pady=6, cursor='hand2')
            b2.pack(side='left', padx=5)
            b2.bind('<Button-1>', lambda e: close_notif('work'))
        else:
            b1 = tk.Label(btn_frame, text='▶  开始专注',
                          font=('Microsoft YaHei UI', 10, 'bold'),
                          bg=THEME['card'], fg=THEME['accent'],
                          padx=15, pady=6, cursor='hand2')
            b1.pack(side='left', padx=5)
            b1.bind('<Button-1>', lambda e: close_notif('work'))

        b_close = tk.Label(btn_frame, text='✕  关闭',
                           font=('Microsoft YaHei UI', 10),
                           bg=THEME['card'], fg=THEME['fg_dim'],
                           padx=15, pady=6, cursor='hand2')
        b_close.pack(side='left', padx=5)
        b_close.bind('<Button-1>', lambda e: close_notif())

        self.play_alert()
        self._notif_after = notif.after(NOTIF_TIMEOUT_MS, close_notif)

    def play_alert(self):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            try:
                winsound.PlaySound('*', winsound.SND_ALIAS)
            except Exception:
                pass

    # ── Display updates ───────────────────────────────────────────────────────
    def _ring_color(self):
        if self.state == 'work':
            return THEME['accent']
        if self.state in ('short_break', 'long_break'):
            return THEME['success']
        return THEME['fg_dim']

    def _tick_display(self):
        """Hot-path update: runs every second during countdown."""
        mins = max(0, self.time_left) // 60
        secs = max(0, self.time_left) % 60
        self.cv.itemconfig(self.time_text, text=f'{mins:02d}:{secs:02d}')

        if self.total_time > 0:
            extent = -360 * self.time_left / self.total_time
        else:
            extent = -360
        self.cv.itemconfig(self._progress_ring, extent=extent)

        self.progress_bar['value'] = (1 - self.time_left / self.total_time) * 100

    def _update_time_color(self):
        self.cv.itemconfig(self.time_text, fill=THEME['fg'])

    def _refresh_display(self):
        """Cold-path update: full redraw on state/phase changes."""
        self._tick_display()
        self.cv.itemconfig(self._progress_ring, outline=self._ring_color())

        state_name = self.get_state_name()
        extra = f'  #{self.pomodoro_count}' if (self.state == 'work' and self.pomodoro_count > 0) else ''
        self.cv.itemconfig(self.state_text, text=f'{state_name}{extra}')

        self._update_time_color()
        self.count_label.configure(text=f'今日完成: {self.session_count} 个番茄')

    def update_controls(self):
        if self.state == 'idle' and not self.is_running:
            self.start_btn.configure(text='▶  开始', fg=THEME['success'])
        elif self.is_running:
            self.start_btn.configure(text='⏸  暂停', fg=THEME['warning'])
        else:
            self.start_btn.configure(text='▶  继续', fg=THEME['success'])

    def update_dots(self):
        count = self.pomodoro_count % self.config_data['pomodoros_before_long']
        for i in range(MAX_DOTS):
            d, c = self.dots[i]
            d.itemconfig(c, fill=THEME['accent'] if i < count else THEME['ring_bg'])

    # ── Controls ──────────────────────────────────────────────────────────────
    def toggle_start_pause(self):
        if self.state == 'idle':
            self.pomodoro_count = 0
            self.start_work()
        elif self.is_running:
            self.is_running = False
            self._cancel_timers()
            self.update_controls()
        else:
            self.is_running = True
            self.update_controls()
            self.count_down()

    def reset_timer(self):
        self._cancel_timers()
        had_work = self.state == 'work'
        self._reset_to_idle()
        if had_work:
            self.pomodoro_count = 0
            self.update_dots()

    def skip_phase(self):
        if self.state == 'idle':
            return
        self._cancel_timers()
        self.on_time_up()

    # ── Settings ──────────────────────────────────────────────────────────────
    def open_settings(self):
        win = tk.Toplevel(self)
        win.title('设置')
        win.configure(bg=THEME['card'])
        win.resizable(False, False)
        win.attributes('-topmost', True)
        self._center_window(win, SETTINGS_W, SETTINGS_H)

        cfg = self.config_data.copy()
        fields = []

        def add_row(parent, label, key, min_v=1, max_v=60, unit='分钟'):
            row = tk.Frame(parent, bg=THEME['card'])
            row.pack(fill='x', padx=20, pady=6)
            tk.Label(row, text=label, font=('Microsoft YaHei UI', 10),
                     bg=THEME['card'], fg=THEME['fg']).pack(side='left')
            var = tk.IntVar(value=cfg[key])
            sp = tk.Spinbox(row, from_=min_v, to=max_v, textvariable=var,
                            width=4, font=('Segoe UI', 10),
                            bg=THEME['card_light'], fg=THEME['fg'],
                            buttonbackground=THEME['card_light'],
                            relief='flat', bd=2)
            sp.pack(side='right')
            tk.Label(row, text=unit, font=('Microsoft YaHei UI', 10),
                     bg=THEME['card'], fg=THEME['fg_dim']).pack(side='right', padx=(0, 8))
            fields.append((key, var))
            sp.bind('<FocusIn>', lambda e, s=sp: s.configure(relief='solid'))
            sp.bind('<FocusOut>', lambda e, s=sp: s.configure(relief='flat'))
            return var

        tk.Label(win, text='⚙  偏好设置',
                 font=('Microsoft YaHei UI', 13, 'bold'),
                 bg=THEME['card'], fg=THEME['fg']).pack(pady=(15, 10))
        ttk.Separator(win, orient='horizontal').pack(fill='x', padx=15, pady=5)

        add_row(win, '🍅 专注时长', 'work_time', 1, 120)
        add_row(win, '☕ 短休息', 'short_break', 1, 30)
        add_row(win, '😴 长休息', 'long_break', 1, 60)
        add_row(win, '🔄 长休息间隔', 'pomodoros_before_long', 2, 8, unit='个番茄')

        row = tk.Frame(win, bg=THEME['card'])
        row.pack(fill='x', padx=20, pady=10)
        atop_var = tk.BooleanVar(value=cfg['always_on_top'])
        tk.Label(row, text='📌 窗口置顶', font=('Microsoft YaHei UI', 10),
                 bg=THEME['card'], fg=THEME['fg']).pack(side='left')
        cb = tk.Checkbutton(row, variable=atop_var, bg=THEME['card'],
                             activebackground=THEME['card'],
                             selectcolor=THEME['card_light'],
                             fg=THEME['fg'], activeforeground=THEME['fg'])
        cb.pack(side='right')
        fields.append(('always_on_top', atop_var))

        def save():
            for key, var in fields:
                self.config_data[key] = var.get()
            self.save_config()
            self.attributes('-topmost', self.config_data.get('always_on_top', False))
            self._cancel_timers()
            self._reset_to_idle()
            win.destroy()

        btn_frame = tk.Frame(win, bg=THEME['card'])
        btn_frame.pack(pady=15)
        save_btn = tk.Label(btn_frame, text='✓  保存', font=('Microsoft YaHei UI', 11, 'bold'),
                            bg=THEME['success_bg'], fg=THEME['success'],
                            padx=30, pady=8, cursor='hand2')
        save_btn.pack()
        save_btn.bind('<Button-1>', lambda e: save())

    # ── Config persistence ────────────────────────────────────────────────────
    def load_config(self):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                cfg = DEFAULT_CONFIG.copy()
                cfg.update(data)
                return cfg
        except Exception:
            return DEFAULT_CONFIG.copy()

    def save_config(self):
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.config_data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ── Cleanup ───────────────────────────────────────────────────────────────
    def destroy(self):
        self._cancel_timers()
        super().destroy()


if __name__ == '__main__':
    app = PomodoroTimer()
    app.mainloop()
