# -*- coding: utf-8 -*-
"""
Desktop deadline widget (CustomTkinter) for the eClass scraper database.
"""

from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
import sqlite3
import sys
import threading
from tkinter import colorchooser
import webbrowser

import customtkinter as ctk
import scraper
from theme_utils import build_palette, compute_dynamic_scale

if getattr(sys, "frozen", False):
  BASE_DIR = Path(sys.executable).resolve().parent
else:
  BASE_DIR = Path(__file__).resolve().parent

CONFIG_PATH = BASE_DIR / "config.json"
STATE_PATH = BASE_DIR / "widget_state.json"

GLYPH_REFRESH = "\u21bb"
GLYPH_CLOSE = "\u2715"
GLYPH_BG = "\u25be"
GLYPH_GEAR = "\u2699"

PRESET_BACKGROUNDS = [
    "#0f172a",  # Midnight Slate (Default)
    "#18181b",  # Zinc Dark
    "#1e1b2e",  # Deep Violet
    "#0f2922",  # Dark Emerald
    "#f8fafc",  # Crisp Light
    "#fef3c7",  # Warm Paper
]


@dataclass
class Settings:
  db_path: Path
  refresh_seconds: int
  purge_outdated: bool
  grace_minutes: int
  max_items: int
  width: int
  height: int
  opacity: float
  bg_color: str
  auto_scale: bool
  manual_scale: float


def load_raw_config() -> dict:
  if CONFIG_PATH.exists():
    try:
      with CONFIG_PATH.open(encoding="utf-8") as f:
        loaded = json.load(f)
        if isinstance(loaded, dict):
          return loaded
    except (OSError, ValueError):
      pass
  return {}


def save_widget_config(settings: Settings) -> None:
  raw = load_raw_config()
  w = raw.get("widget", {})
  if not isinstance(w, dict):
    w = {}
  w.update({
      "refresh_seconds": settings.refresh_seconds,
      "purge_outdated": settings.purge_outdated,
      "grace_minutes": settings.grace_minutes,
      "max_items": settings.max_items,
      "width": settings.width,
      "height": settings.height,
      "opacity": settings.opacity,
      "bg_color": settings.bg_color,
      "auto_scale": settings.auto_scale,
      "manual_scale": settings.manual_scale,
  })
  raw["widget"] = w
  try:
    CONFIG_PATH.write_text(
        json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8"
    )
  except OSError:
    pass


def load_settings() -> Settings:
  raw = load_raw_config()
  w = raw.get("widget", {})
  if not isinstance(w, dict):
    w = {}
  db_path = Path(raw.get("db_path", "eclass.db"))
  if not db_path.is_absolute():
    db_path = BASE_DIR / db_path
  return Settings(
      db_path=db_path,
      refresh_seconds=max(5, int(w.get("refresh_seconds", 30))),
      purge_outdated=bool(w.get("purge_outdated", True)),
      grace_minutes=max(0, int(w.get("grace_minutes", 0))),
      max_items=max(1, int(w.get("max_items", 50))),
      width=int(w.get("width", 350)),
      height=int(w.get("height", 480)),
      opacity=min(1.0, max(0.35, float(w.get("opacity", 0.95)))),
      bg_color=str(w.get("bg_color", "#0f172a")),
      auto_scale=bool(w.get("auto_scale", True)),
      manual_scale=min(1.6, max(0.75, float(w.get("manual_scale", 1.0)))),
  )


def load_state() -> dict:
  try:
    with STATE_PATH.open(encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, dict) else {}
  except (OSError, ValueError):
    return {}


def save_state(state: dict) -> None:
  try:
    with STATE_PATH.open("w", encoding="utf-8") as f:
      json.dump(state, f)
  except OSError:
    pass


class WidgetError(Exception):
  """Raised with a user-friendly message when the data cannot be loaded."""


@dataclass
class Task:
  id: int
  course: str
  title: str
  deadline: datetime
  url: str


def load_tasks(settings: Settings, now: datetime) -> list[Task]:
  if not settings.db_path.exists():
    raise WidgetError(
        f"Database not found:\n{settings.db_path}\nRun scraper first."
    )
  cutoff = (now - timedelta(minutes=settings.grace_minutes)).isoformat(
      timespec="minutes"
  )
  uri = settings.db_path.resolve().as_uri() + "?mode=rw"
  try:
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as conn:
      if settings.purge_outdated:
        conn.execute("DELETE FROM deadlines WHERE deadline < ?", (cutoff,))
        conn.commit()
      rows = conn.execute(
          "SELECT d.id, COALESCE(c.title, d.course_code), d.title, "
          "d.deadline, COALESCE(d.url, '') "
          "FROM deadlines d LEFT JOIN courses c ON c.code = d.course_code "
          "WHERE d.deadline >= ? ORDER BY d.deadline ASC LIMIT ?",
          (cutoff, settings.max_items),
      ).fetchall()
  except sqlite3.Error as exc:
    raise WidgetError(f"Database error:\n{exc}") from exc

  tasks = []
  for row_id, course, title, deadline, url in rows:
    try:
      parsed = datetime.fromisoformat(deadline)
    except ValueError:
      continue
    tasks.append(Task(row_id, course, title, parsed, url))
  return tasks


def describe_deadline(
    deadline: datetime, now: datetime, palette: dict[str, str]
) -> tuple[str, str]:
  secs = int((deadline - now).total_seconds())
  if secs <= 0:
    return "due now", palette["RED"]
  days, rem = divmod(secs, 86400)
  hours, rem = divmod(rem, 3600)
  minutes = rem // 60
  if days:
    text = f"{days}d {hours}h left"
  elif hours:
    text = f"{hours}h {minutes}m left"
  else:
    text = f"{minutes}m left"
  if secs < 86400:
    return text, palette["RED"]
  if secs < 3 * 86400:
    return text, palette["ORANGE"]
  return text, palette["GREEN"]


class SettingsDialog(ctk.CTkToplevel):
  """Παράθυρο ρυθμίσεων εμφάνισης (Scaling, Background Color, Opacity)."""

  def __init__(self, master: "DeadlineWidget"):
    super().__init__(master)
    self.widget = master
    self.s = master.settings

    self.title("Ρυθμίσεις Εμφάνισης")
    self.resizable(False, False)
    self.attributes("-topmost", True)
    self.geometry("360x420")

    container = ctk.CTkFrame(self, fg_color="transparent")
    container.pack(fill="both", expand=True, padx=18, pady=16)

    # 1. SCALING
    ctk.CTkLabel(
        container,
        text="Μέγεθος & Κλιμάκωση (Scaling)",
        font=ctk.CTkFont(size=14, weight="bold"),
    ).pack(anchor="w", pady=(0, 6))

    self.auto_var = ctk.BooleanVar(value=self.s.auto_scale)
    self.auto_switch = ctk.CTkSwitch(
        container,
        text="Αυτόματη προσαρμογή στην ανάλυση οθόνης",
        variable=self.auto_var,
        command=self._on_auto_toggle,
    )
    self.auto_switch.pack(anchor="w", pady=(0, 8))

    scale_row = ctk.CTkFrame(container, fg_color="transparent")
    scale_row.pack(fill="x")
    ctk.CTkLabel(scale_row, text="Χειροκίνητο Μέγεθος:").pack(side="left")
    self.scale_lbl = ctk.CTkLabel(
        scale_row, text=f"{int(self.s.manual_scale * 100)}%"
    )
    self.scale_lbl.pack(side="right")

    self.scale_slider = ctk.CTkSlider(
        container,
        from_=0.75,
        to=1.50,
        number_of_steps=15,
        command=self._on_scale_change,
    )
    self.scale_slider.set(self.s.manual_scale)
    self.scale_slider.pack(fill="x", pady=(4, 14))
    if self.s.auto_scale:
      self.scale_slider.configure(state="disabled")

    # 2. BACKGROUND COLOR
    ctk.CTkLabel(
        container,
        text="Χρώμα Φόντου (Auto-Contrast)",
        font=ctk.CTkFont(size=14, weight="bold"),
    ).pack(anchor="w", pady=(0, 6))

    color_row = ctk.CTkFrame(container, fg_color="transparent")
    color_row.pack(fill="x", pady=(0, 8))

    self.color_btn = ctk.CTkButton(
        color_row,
        text=self.s.bg_color,
        fg_color=self.s.bg_color,
        border_width=1,
        width=110,
        command=self._pick_color,
    )
    self.color_btn.pack(side="left")

    ctk.CTkButton(
        color_row,
        text="Επιλογή Χρώματος...",
        width=145,
        command=self._pick_color,
    ).pack(side="right")

    presets_row = ctk.CTkFrame(container, fg_color="transparent")
    presets_row.pack(fill="x", pady=(0, 14))
    for hex_c in PRESET_BACKGROUNDS:
      ctk.CTkButton(
          presets_row,
          text="",
          width=42,
          height=26,
          corner_radius=6,
          fg_color=hex_c,
          border_width=1,
          border_color="#888888",
          command=lambda c=hex_c: self._apply_bg(c),
      ).pack(side="left", padx=4)

    # 3. OPACITY
    op_row = ctk.CTkFrame(container, fg_color="transparent")
    op_row.pack(fill="x")
    ctk.CTkLabel(
        op_row,
        text="Διαφάνεια (Opacity)",
        font=ctk.CTkFont(size=14, weight="bold"),
    ).pack(side="left")
    self.op_lbl = ctk.CTkLabel(op_row, text=f"{int(self.s.opacity * 100)}%")
    self.op_lbl.pack(side="right")

    self.op_slider = ctk.CTkSlider(
        container,
        from_=0.35,
        to=1.00,
        number_of_steps=65,
        command=self._on_opacity_change,
    )
    self.op_slider.set(self.s.opacity)
    self.op_slider.pack(fill="x", pady=(4, 18))

    # SAVE & CLOSE
    bottom_row = ctk.CTkFrame(container, fg_color="transparent")
    bottom_row.pack(fill="x", side="bottom")

    ctk.CTkButton(
        bottom_row,
        text="Επαναφορά",
        fg_color="transparent",
        border_width=1,
        width=105,
        command=self._reset_defaults,
    ).pack(side="left")

    ctk.CTkButton(
        bottom_row,
        text="Αποθήκευση & Κλείσιμο",
        font=ctk.CTkFont(weight="bold"),
        width=175,
        command=self._save_close,
    ).pack(side="right")

  def _on_auto_toggle(self) -> None:
    self.s.auto_scale = self.auto_var.get()
    if self.s.auto_scale:
      self.scale_slider.configure(state="disabled")
    else:
      self.scale_slider.configure(state="normal")
    self.widget.apply_appearance()

  def _on_scale_change(self, val: float) -> None:
    self.s.manual_scale = round(val, 2)
    self.scale_lbl.configure(text=f"{int(self.s.manual_scale * 100)}%")
    self.widget.apply_appearance()

  def _pick_color(self) -> None:
    chosen = colorchooser.askcolor(
        title="Επιλογή Χρώματος Φόντου", initialcolor=self.s.bg_color
    )
    if chosen and chosen[1]:
      self._apply_bg(chosen[1])

  def _apply_bg(self, hex_color: str) -> None:
    self.s.bg_color = hex_color
    self.color_btn.configure(fg_color=hex_color, text=hex_color)
    self.widget.apply_appearance()

  def _on_opacity_change(self, val: float) -> None:
    self.s.opacity = round(val, 2)
    self.op_lbl.configure(text=f"{int(self.s.opacity * 100)}%")
    self.widget.apply_appearance()

  def _reset_defaults(self) -> None:
    self.s.auto_scale = True
    self.s.manual_scale = 1.0
    self.s.bg_color = "#0f172a"
    self.s.opacity = 0.95

    self.auto_var.set(True)
    self.scale_slider.set(1.0)
    self.scale_lbl.configure(text="100%")
    self.op_slider.set(0.95)
    self.op_lbl.configure(text="95%")
    self._apply_bg("#0f172a")
    self._on_auto_toggle()

  def _save_close(self) -> None:
    save_widget_config(self.s)
    self.destroy()


class DeadlineWidget(ctk.CTk):

  def __init__(self, settings: Settings):
    super().__init__()
    self.settings = settings
    self.palette = build_palette(settings.bg_color)
    self.state_data = load_state()
    self.pinned = bool(self.state_data.get("pinned", False))
    self._signature = None
    self._cards: dict[
        int,
        tuple[
            Task,
            ctk.CTkFrame,
            ctk.CTkLabel,
            ctk.CTkLabel,
            ctk.CTkLabel,
            ctk.CTkLabel,
            ctk.CTkFrame,
        ],
    ] = {}
    self._after_id = None
    self._drag_offset = (0, 0)
    self._is_syncing = False
    self._settings_win: SettingsDialog | None = None

    self._configure_window()
    self._build_layout()
    self.apply_appearance()
    self._bind_focus_behavior()
    self.refresh()

  def _configure_window(self) -> None:
    s = self.settings
    self.title("Deadlines")
    self.overrideredirect(True)
    self.attributes("-topmost", self.pinned)
    x = int(self.state_data.get("x", 60))
    y = int(self.state_data.get("y", 60))
    self.geometry(f"{s.width}x{s.height}+{x}+{y}")
    self.protocol("WM_DELETE_WINDOW", self.close)

  def apply_appearance(self) -> None:
    """Εφαρμόζει live το scaling, το opacity και την auto-contrast παλέτα."""
    s = self.settings
    self.palette = build_palette(s.bg_color)
    p = self.palette

    # 1. Dynamic ή Manual Scaling
    scale = compute_dynamic_scale(self) if s.auto_scale else s.manual_scale
    ctk.set_widget_scaling(scale)
    ctk.set_window_scaling(scale)

    # 2. Opacity
    try:
      self.attributes("-alpha", s.opacity)
    except Exception:
      pass

    # 3. Χρώματα βασικού παραθύρου & Header
    self.configure(fg_color=p["BG"])
    self.shell.configure(fg_color=p["BG"], border_color=p["BORDER"])
    self.header.configure(fg_color=p["HEADER_BG"])
    self.title_lbl.configure(text_color=p["TEXT"])
    self.count_label.configure(text_color=p["MUTED"])
    self.footer.configure(text_color=p["MUTED"])

    self.close_btn.configure(hover_color=p["RED"], text_color=p["TEXT"])
    self.bg_btn.configure(hover_color=p["BORDER"], text_color=p["TEXT"])
    self.gear_btn.configure(hover_color=p["BORDER"], text_color=p["TEXT"])
    self.sync_btn.configure(
        fg_color=p["CARD_BG"], hover_color=p["ACCENT"], text_color=p["TEXT"]
    )
    self.pin_btn.configure(hover_color=p["BORDER"], text_color=p["TEXT"])
    self._style_pin_button()

    # 4. Ενημέρωση υπάρχοντων καρτών & countdowns
    now = datetime.now()
    for (
        task,
        card,
        course_lbl,
        title_lbl,
        date_lbl,
        cd_lbl,
        accent,
    ) in self._cards.values():
      card.configure(fg_color=p["CARD_BG"])
      course_lbl.configure(text_color=p["MUTED"])
      title_lbl.configure(text_color=p["TEXT"])
      date_lbl.configure(text_color=p["MUTED"])
      text, color = describe_deadline(task.deadline, now, p)
      cd_lbl.configure(text=text, text_color=color)
      accent.configure(fg_color=color)

  def _bind_focus_behavior(self) -> None:
    self.bind("<FocusOut>", self._on_focus_out)
    self.bind("<Button-1>", self._on_window_click, add="+")

  def _on_focus_out(self, _event) -> None:
    if not self.pinned:
      self.after(50, self._check_and_lower)

  def _check_and_lower(self) -> None:
    try:
      if (
          self._settings_win is not None
          and self._settings_win.winfo_exists()
      ):
        return
      if not self.pinned and self.focus_displayof() is None:
        self.lower()
    except Exception:
      pass

  def _on_window_click(self, _event) -> None:
    self.lift()
    self.focus_force()

  def send_to_background(self) -> None:
    if self.pinned:
      self.pinned = False
      self.attributes("-topmost", False)
      self._style_pin_button()
      self._persist_state()
    self.lower()

  def open_settings(self) -> None:
    if self._settings_win is None or not self._settings_win.winfo_exists():
      self._settings_win = SettingsDialog(self)
    else:
      self._settings_win.focus()

  def _build_layout(self) -> None:
    p = self.palette
    self.shell = ctk.CTkFrame(
        self,
        corner_radius=0,
        fg_color=p["BG"],
        border_width=1,
        border_color=p["BORDER"],
    )
    self.shell.pack(fill="both", expand=True)

    self.header = ctk.CTkFrame(
        self.shell, corner_radius=0, fg_color=p["HEADER_BG"], height=42
    )
    self.header.pack(fill="x")
    self.header.pack_propagate(False)

    self.title_lbl = ctk.CTkLabel(
        self.header,
        text="Deadlines",
        font=ctk.CTkFont(size=15, weight="bold"),
        text_color=p["TEXT"],
    )
    self.title_lbl.pack(side="left", padx=(12, 6))
    self.count_label = ctk.CTkLabel(
        self.header, text="", font=ctk.CTkFont(size=12), text_color=p["MUTED"]
    )
    self.count_label.pack(side="left")

    # Κουμπί Κλεισίματος (✕)
    self.close_btn = ctk.CTkButton(
        self.header,
        text=GLYPH_CLOSE,
        width=26,
        height=28,
        fg_color="transparent",
        hover_color=p["RED"],
        text_color=p["TEXT"],
        command=self.close,
    )
    self.close_btn.pack(side="right", padx=(0, 6))

    # Κουμπί Αποστολής στο Παρασκήνιο (▾)
    self.bg_btn = ctk.CTkButton(
        self.header,
        text=GLYPH_BG,
        width=26,
        height=28,
        fg_color="transparent",
        hover_color=p["BORDER"],
        text_color=p["TEXT"],
        font=ctk.CTkFont(size=14, weight="bold"),
        command=self.send_to_background,
    )
    self.bg_btn.pack(side="right", padx=1)

    # Κουμπί Ρυθμίσεων (⚙)
    self.gear_btn = ctk.CTkButton(
        self.header,
        text=GLYPH_GEAR,
        width=28,
        height=28,
        fg_color="transparent",
        hover_color=p["BORDER"],
        text_color=p["TEXT"],
        font=ctk.CTkFont(size=14),
        command=self.open_settings,
    )
    self.gear_btn.pack(side="right", padx=1)

    # Κουμπί Χειροκίνητου Συγχρονισμού (↻ Sync)
    self.sync_btn = ctk.CTkButton(
        self.header,
        text=f"{GLYPH_REFRESH} Sync",
        width=56,
        height=28,
        fg_color=p["CARD_BG"],
        hover_color=p["ACCENT"],
        text_color=p["TEXT"],
        font=ctk.CTkFont(size=12, weight="bold"),
        command=self.manual_sync,
    )
    self.sync_btn.pack(side="right", padx=2)

    # Κουμπί Καρφιτσώματος (Pin)
    self.pin_btn = ctk.CTkButton(
        self.header,
        text="Pin",
        width=36,
        height=28,
        hover_color=p["BORDER"],
        text_color=p["TEXT"],
        command=self.toggle_pin,
    )
    self.pin_btn.pack(side="right", padx=2)
    self._style_pin_button()

    for draggable in (self.header, self.title_lbl, self.count_label):
      draggable.bind("<ButtonPress-1>", self._start_drag)
      draggable.bind("<B1-Motion>", self._on_drag)
      draggable.bind("<ButtonRelease-1>", self._end_drag)

    self.body = ctk.CTkScrollableFrame(self.shell, fg_color="transparent")
    self.body.pack(fill="both", expand=True, padx=4, pady=(6, 0))

    self.footer = ctk.CTkLabel(
        self.shell,
        text="",
        font=ctk.CTkFont(size=11),
        text_color=p["MUTED"],
        height=22,
    )
    self.footer.pack(fill="x", pady=(0, 4))

  def manual_sync(self) -> None:
    if self._is_syncing:
      return
    self._is_syncing = True
    self.sync_btn.configure(state="disabled", text="Syncing...")
    self.footer.configure(
        text="Syncing with eClass...", text_color=self.palette["ACCENT"]
    )
    threading.Thread(target=self._run_sync_worker, daemon=True).start()

  def _run_sync_worker(self) -> None:
    error_msg = None
    try:
      scraper.main()
    except SystemExit as exc:
      error_msg = str(exc)
    except Exception as exc:
      error_msg = f"Sync error: {exc}"
    self.after(0, lambda: self._on_sync_complete(error_msg))

  def _on_sync_complete(self, error_msg: str | None) -> None:
    self._is_syncing = False
    self.sync_btn.configure(state="normal", text=f"{GLYPH_REFRESH} Sync")
    if error_msg:
      self.footer.configure(text=error_msg[:55], text_color=self.palette["RED"])
    else:
      self.refresh()
      now_str = datetime.now().strftime("%H:%M:%S")
      self.footer.configure(
          text=f"Synced at {now_str}", text_color=self.palette["GREEN"]
      )

  def _start_drag(self, event) -> None:
    self._drag_offset = (
        event.x_root - self.winfo_x(),
        event.y_root - self.winfo_y(),
    )

  def _on_drag(self, event) -> None:
    dx, dy = self._drag_offset
    self.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

  def _end_drag(self, _event) -> None:
    self._persist_state()

  def toggle_pin(self) -> None:
    self.pinned = not self.pinned
    self.attributes("-topmost", self.pinned)
    if self.pinned:
      self.lift()
    self._style_pin_button()
    self._persist_state()

  def _style_pin_button(self) -> None:
    self.pin_btn.configure(
        fg_color=self.palette["ACCENT"] if self.pinned else "transparent"
    )

  def _persist_state(self) -> None:
    self.state_data.update(
        {"x": self.winfo_x(), "y": self.winfo_y(), "pinned": self.pinned}
    )
    save_state(self.state_data)

  def close(self) -> None:
    if self._after_id is not None:
      self.after_cancel(self._after_id)
    self._persist_state()
    self.destroy()

  def refresh(self) -> None:
    if self._after_id is not None:
      self.after_cancel(self._after_id)
    now = datetime.now()
    message = None
    tasks: list[Task] = []
    try:
      tasks = load_tasks(self.settings, now)
    except WidgetError as exc:
      message = str(exc)

    signature = (tuple((t.id, t.deadline) for t in tasks), message)
    if signature != self._signature:
      self._rebuild(tasks, message)
      self._signature = signature
    self._update_countdowns(now)

    self.count_label.configure(
        text=f"{len(tasks)} upcoming" if not message else ""
    )
    if not self._is_syncing:
      self.footer.configure(
          text=f"Updated {now.strftime('%H:%M:%S')}",
          text_color=self.palette["MUTED"],
      )
    self._after_id = self.after(
        self.settings.refresh_seconds * 1000, self.refresh
    )

  def _rebuild(self, tasks: list[Task], message: str | None) -> None:
    for child in self.body.winfo_children():
      child.destroy()
    self._cards.clear()

    if message or not tasks:
      ctk.CTkLabel(
          self.body,
          text=message or "No upcoming deadlines.",
          text_color=self.palette["MUTED"],
          wraplength=self.settings.width - 50,
          justify="center",
      ).pack(pady=40, padx=10)
      return
    for task in tasks:
      self._build_card(task)

  def _build_card(self, task: Task) -> None:
    p = self.palette
    wrap = self.settings.width - 70
    card = ctk.CTkFrame(self.body, corner_radius=10, fg_color=p["CARD_BG"])
    card.pack(fill="x", padx=4, pady=4)
    card.grid_columnconfigure(1, weight=1)

    accent = ctk.CTkFrame(card, width=5, corner_radius=3, fg_color=p["GREEN"])
    accent.grid(row=0, column=0, sticky="ns", padx=(6, 0), pady=8)

    content = ctk.CTkFrame(card, fg_color="transparent")
    content.grid(row=0, column=1, sticky="ew", padx=10, pady=6)

    course_lbl = ctk.CTkLabel(
        content,
        text=task.course,
        font=ctk.CTkFont(size=11),
        text_color=p["MUTED"],
        anchor="w",
        justify="left",
        wraplength=wrap,
    )
    course_lbl.pack(fill="x")

    title_lbl = ctk.CTkLabel(
        content,
        text=task.title,
        font=ctk.CTkFont(size=14, weight="bold"),
        text_color=p["TEXT"],
        anchor="w",
        justify="left",
        wraplength=wrap,
    )
    title_lbl.pack(fill="x")

    bottom = ctk.CTkFrame(content, fg_color="transparent")
    bottom.pack(fill="x", pady=(2, 0))
    date_lbl = ctk.CTkLabel(
        bottom,
        text=task.deadline.strftime("%a %d %b, %H:%M"),
        font=ctk.CTkFont(size=12),
        text_color=p["MUTED"],
    )
    date_lbl.pack(side="left")
    countdown = ctk.CTkLabel(
        bottom, text="", font=ctk.CTkFont(size=12, weight="bold")
    )
    countdown.pack(side="right")

    self._bind_open(card, task.url)
    self._cards[task.id] = (
        task,
        card,
        course_lbl,
        title_lbl,
        date_lbl,
        countdown,
        accent,
    )

  def _bind_open(self, widget, url: str) -> None:
    if not url:
      return
    widget.bind("<Double-Button-1>", lambda _e: webbrowser.open(url))
    for child in widget.winfo_children():
      self._bind_open(child, url)

  def _update_countdowns(self, now: datetime) -> None:
    for task, _card, _c, _t, _d, label, accent in self._cards.values():
      text, color = describe_deadline(task.deadline, now, self.palette)
      label.configure(text=text, text_color=color)
      accent.configure(fg_color=color)


def main() -> None:
  ctk.set_appearance_mode("dark")
  ctk.set_default_color_theme("blue")
  app = DeadlineWidget(load_settings())
  app.mainloop()


if __name__ == "__main__":
  main()