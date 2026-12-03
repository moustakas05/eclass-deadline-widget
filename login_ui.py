# -*- coding: utf-8 -*-
"""University selection and credential dialogs for Open eClass."""

import json
from pathlib import Path
import sys

import customtkinter as ctk

if getattr(sys, "frozen", False):
  BASE_DIR = Path(sys.executable).resolve().parent
else:
  BASE_DIR = Path(__file__).resolve().parent

CONFIG_PATH = BASE_DIR / "config.json"
UNIVERSITIES_PATH = BASE_DIR / "universities.json"

BG = "#0f172a"
CARD_BG = "#1e293b"
BORDER = "#334155"
TEXT = "#f1f5f9"
MUTED = "#94a3b8"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#2563eb"
RED = "#ef4444"


def _read_json(path: Path) -> dict:
  try:
    with path.open(encoding="utf-8") as f:
      data = json.load(f)
    return data if isinstance(data, dict) else {}
  except (OSError, ValueError):
    return {}


def _credential_path(university_id: str) -> Path:
  """Keep credentials separate so changing universities cannot reuse a password."""
  safe_id = "".join(c for c in university_id if c.isalnum() or c in "-_")
  return BASE_DIR / f".env.{safe_id}"


def _write_selected_university(university: dict) -> None:
  config = _read_json(CONFIG_PATH)
  university_id = university["id"]
  # Keep the existing UOWM database name for backward compatibility. Other
  # institutions get isolated databases because course codes are not global.
  db_name = "eclass.db" if university_id == "uowm" else f"eclass_{university_id}.db"
  config.update({
      "university_id": university_id,
      "university_name": university["name"],
      "url": university["url"],
      "auth_method": university.get("auth_method", "unknown"),
      "db_path": db_name,
  })
  CONFIG_PATH.write_text(
      json.dumps(config, indent=2, ensure_ascii=False) + "\n",
      encoding="utf-8",
  )


class UniversitySelectionDialog(ctk.CTk):
  def __init__(self, universities: list[dict], selected_id: str = "uowm"):
    super().__init__()
    self.selected_university: dict | None = None
    self.by_label = {
        f'{item["name"]} — {item["url"]}': item for item in universities
    }
    self.title("Επιλογή Πανεπιστημίου")
    self.resizable(False, False)
    self.configure(fg_color=BG)
    self.attributes("-topmost", True)

    width, height = 460, 285
    x = (self.winfo_screenwidth() // 2) - (width // 2)
    y = (self.winfo_screenheight() // 2) - (height // 2)
    self.geometry(f"{width}x{height}+{x}+{y}")

    frame = ctk.CTkFrame(
        self, fg_color=CARD_BG, corner_radius=12,
        border_width=1, border_color=BORDER,
    )
    frame.pack(fill="both", expand=True, padx=16, pady=16)

    ctk.CTkLabel(
        frame, text="Open eClass",
        font=ctk.CTkFont(size=19, weight="bold"), text_color=TEXT,
    ).pack(pady=(18, 4))
    ctk.CTkLabel(
        frame, text="Επιλέξτε το πανεπιστήμιό σας",
        font=ctk.CTkFont(size=12), text_color=MUTED,
    ).pack(pady=(0, 12))

    selected = next(
        (item for item in universities if item["id"] == selected_id),
        universities[0],
    )
    self.university_var = ctk.StringVar(
        value=f'{selected["name"]} — {selected["url"]}'
    )
    ctk.CTkOptionMenu(
        frame, values=list(self.by_label), variable=self.university_var,
        width=405, height=38, command=self._update_status,
    ).pack(pady=(0, 10))

    self.status_label = ctk.CTkLabel(
        frame, text="", font=ctk.CTkFont(size=11),
        text_color=MUTED, wraplength=400, justify="center",
    )
    self.status_label.pack(padx=12, pady=(0, 8))
    self._update_status(self.university_var.get())

    ctk.CTkButton(
        frame, text="Συνέχεια", width=260, height=38,
        corner_radius=8, fg_color=ACCENT, hover_color=ACCENT_HOVER,
        text_color=TEXT, font=ctk.CTkFont(size=14, weight="bold"),
        command=self._submit,
    ).pack(pady=(4, 14))

  def _update_status(self, label: str) -> None:
    university = self.by_label.get(label)
    if not university:
      return
    if university.get("auth_method") == "cas" and university.get("status") == "supported":
      message = "Η σύνδεση CAS υποστηρίζεται από την εφαρμογή."
      color = "#86efac"
    else:
      message = (
          "Καταχωρισμένο ίδρυμα — η σύνδεση δεν έχει ακόμη υλοποιηθεί "
          "και δοκιμαστεί. Δεν θα γίνει προσπάθεια σύνδεσης."
      )
      color = "#fbbf24"
    self.status_label.configure(text=message, text_color=color)

  def _submit(self) -> None:
    university = self.by_label.get(self.university_var.get())
    if not university:
      self.status_label.configure(
          text="Παρακαλώ επιλέξτε ένα πανεπιστήμιο.", text_color=RED
      )
      return
    try:
      _write_selected_university(university)
    except OSError as exc:
      self.status_label.configure(
          text=f"Δεν ήταν δυνατή η αποθήκευση της επιλογής: {exc}",
          text_color=RED,
      )
      return
    self.selected_university = university
    self.destroy()


def select_university() -> dict | None:
  catalog = _read_json(UNIVERSITIES_PATH)
  universities = catalog.get("universities", [])
  if not isinstance(universities, list) or not universities:
    raise RuntimeError(f"University catalog is missing or empty: {UNIVERSITIES_PATH}")
  config = _read_json(CONFIG_PATH)
  ctk.set_appearance_mode("dark")
  ctk.set_default_color_theme("blue")
  dialog = UniversitySelectionDialog(
      universities, config.get("university_id", "uowm")
  )
  dialog.mainloop()
  return dialog.selected_university


class LoginDialog(ctk.CTk):
  def __init__(self, university_name: str, error_msg: str = ""):
    super().__init__()
    self.credentials: tuple[str, str] | None = None
    self.title(f"{university_name} — Open eClass")
    self.resizable(False, False)
    self.configure(fg_color=BG)
    self.attributes("-topmost", True)

    width, height = 350, 355
    x = (self.winfo_screenwidth() // 2) - (width // 2)
    y = (self.winfo_screenheight() // 2) - (height // 2)
    self.geometry(f"{width}x{height}+{x}+{y}")

    frame = ctk.CTkFrame(
        self, fg_color=CARD_BG, corner_radius=12,
        border_width=1, border_color=BORDER,
    )
    frame.pack(fill="both", expand=True, padx=16, pady=16)
    ctk.CTkLabel(
        frame, text="Open eClass",
        font=ctk.CTkFont(size=18, weight="bold"), text_color=TEXT,
    ).pack(pady=(18, 2))
    ctk.CTkLabel(
        frame, text="Εισάγετε τα ιδρυματικά σας στοιχεία",
        font=ctk.CTkFont(size=12), text_color=MUTED,
    ).pack(pady=(0, 14))

    self.user_entry = ctk.CTkEntry(
        frame, placeholder_text="Username", width=260, height=36,
    )
    self.user_entry.pack(pady=6)
    self.pass_entry = ctk.CTkEntry(
        frame, placeholder_text="Password", show="•", width=260, height=36,
    )
    self.pass_entry.pack(pady=6)
    self.pass_entry.bind("<Return>", lambda _e: self._submit())

    self.remember_var = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(
        frame, text="Αποθήκευση στοιχείων σύνδεσης",
        variable=self.remember_var, font=ctk.CTkFont(size=12),
        text_color=TEXT,
    ).pack(pady=(10, 4))
    self.status_label = ctk.CTkLabel(
        frame, text=error_msg, font=ctk.CTkFont(size=11),
        text_color=RED, height=18,
    )
    self.status_label.pack(pady=(2, 6))
    ctk.CTkButton(
        frame, text="Σύνδεση", width=260, height=38, corner_radius=8,
        fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=TEXT,
        font=ctk.CTkFont(size=14, weight="bold"), command=self._submit,
    ).pack(pady=(2, 16))
    self.user_entry.focus()

  def _submit(self) -> None:
    username = self.user_entry.get().strip()
    password = self.pass_entry.get()
    if not username or not password:
      self.status_label.configure(text="Συμπληρώστε username και password.")
      return
    if self.remember_var.get():
      try:
        # Restrict the credential file to the current Windows user.
        path = _credential_path(self.university_id)
        path.write_text(
            f"ECLASS_USERNAME={username}\nECLASS_PASSWORD={password}\n",
            encoding="utf-8",
        )
      except OSError as exc:
        self.status_label.configure(text=f"Αποτυχία αποθήκευσης: {exc}")
        return
    self.credentials = (username, password)
    self.destroy()


def prompt_credentials(
    university_id: str = "uowm",
    university_name: str = "Open eClass",
    error_msg: str = "",
) -> tuple[str, str] | None:
  ctk.set_appearance_mode("dark")
  ctk.set_default_color_theme("blue")
  dialog = LoginDialog(university_name, error_msg=error_msg)
  dialog.university_id = university_id
  dialog.mainloop()
  return dialog.credentials
