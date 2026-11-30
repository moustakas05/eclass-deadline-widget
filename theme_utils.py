# -*- coding: utf-8 -*-
"""
Theme & Scaling utilities (Auto-contrast palette & DPI/resolution scaling).
"""

import customtkinter as ctk


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
  h = hex_color.lstrip("#")
  if len(h) != 6:
    return (15, 23, 42)
  return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
  return "#{:02x}{:02x}{:02x}".format(
      max(0, min(255, rgb[0])),
      max(0, min(255, rgb[1])),
      max(0, min(255, rgb[2])),
  )


def get_luminance(hex_color: str) -> float:
  """Σχετική φωτεινότητα (0.0 = μαύρο, 1.0 = λευκό)."""
  r, g, b = hex_to_rgb(hex_color)
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


def build_palette(bg_hex: str) -> dict[str, str]:
  """
  Παράγει αυτόματα όλα τα χρώματα του widget (header, cards, borders, text, muted)
  με βάση τη φωτεινότητα του background που επέλεξε ο χρήστης.
  """
  lum = get_luminance(bg_hex)
  r, g, b = hex_to_rgb(bg_hex)
  is_light = lum > 0.55

  if is_light:
    # Ανοιχτό φόντο -> σκούρο κείμενο & ελαφρώς πιο σκούρες κάρτες
    return {
        "BG": bg_hex,
        "HEADER_BG": rgb_to_hex((r - 14, g - 14, b - 14)),
        "CARD_BG": rgb_to_hex((r - 22, g - 22, b - 22)),
        "BORDER": rgb_to_hex((r - 45, g - 45, b - 45)),
        "TEXT": "#0f172a",
        "MUTED": "#475569",
        "RED": "#dc2626",
        "ORANGE": "#d97706",
        "GREEN": "#16a34a",
        "ACCENT": "#2563eb",
    }
  else:
    # Σκούρο φόντο -> ανοιχτό κείμενο & ελαφρώς πιο φωτεινές κάρτες
    return {
        "BG": bg_hex,
        "HEADER_BG": rgb_to_hex((r + 6, g + 8, b + 12)),
        "CARD_BG": rgb_to_hex((r + 16, g + 18, b + 24)),
        "BORDER": rgb_to_hex((r + 36, g + 40, b + 48)),
        "TEXT": "#f1f5f9",
        "MUTED": "#94a3b8",
        "RED": "#ef4444",
        "ORANGE": "#f59e0b",
        "GREEN": "#22c55e",
        "ACCENT": "#3b82f6",
    }


def compute_dynamic_scale(root: ctk.CTk) -> float:
  """
  Υπολογίζει αυτόματο scale factor ανάλογα με την ανάλυση της οθόνης
  (1920px -> 1.0x, 2560px -> ~1.33x, 3840px -> 1.60x, 1366px -> 0.80x).
  """
  screen_w = root.winfo_screenwidth()
  raw_scale = screen_w / 1920.0
  return round(max(0.80, min(1.60, raw_scale)), 2)