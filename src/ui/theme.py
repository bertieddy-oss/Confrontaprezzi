"""Colori, stili e piccoli componenti riutilizzabili (l'equivalente del foglio di stile)."""

import flet as ft

BG = "#0f1216"
PANEL = "#171b21"
LINE = "#262c35"
TEXT = "#e8ebef"
MUTED = "#8a94a3"
ACCENT = "#ffb020"
ON_ACCENT = "#1a1200"
GOOD = "#3ecf8e"
BAD = "#ff6b6b"

MEDALS = {1: ACCENT, 2: "#c0c7d1", 3: "#c98a4b"}
SERIES = ["#ffb020", "#3ecf8e", "#4da3ff", "#ff6b9a", "#b38cff", "#5fd4d4", "#ff8f4d"]

RADIUS = 14
GAP = 12


def app_theme() -> ft.Theme:
    return ft.Theme(color_scheme_seed=ACCENT)


def eur(v: float) -> str:
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def muted(text: str, size: int = 13, **kw) -> ft.Text:
    return ft.Text(text, size=size, color=MUTED, **kw)


def title(text: str, size: int = 18) -> ft.Text:
    return ft.Text(text, size=size, weight=ft.FontWeight.BOLD, color=TEXT)


def stars(rating: float) -> ft.Row:
    return ft.Row(
        [ft.Icon(ft.Icons.STAR_ROUNDED, size=14, color=ACCENT), muted(f"{rating:.1f}", size=12)],
        spacing=2, tight=True,
    )


def card(*controls: ft.Control, padding: int = 16, **kw) -> ft.Container:
    return ft.Container(
        content=ft.Column(list(controls), spacing=8, tight=True),
        bgcolor=PANEL,
        border=ft.Border.all(1, LINE),
        border_radius=RADIUS,
        padding=padding,
        **kw,
    )


def accent_button(text: str, on_click=None, url: str | None = None, icon=None) -> ft.Button:
    return ft.Button(
        content=text,
        icon=icon,
        url=url,
        on_click=on_click,
        bgcolor=ACCENT,
        color=ON_ACCENT,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=999)),
    )


def outline_button(text: str, on_click=None, icon=None) -> ft.OutlinedButton:
    return ft.OutlinedButton(
        content=text,
        icon=icon,
        on_click=on_click,
        style=ft.ButtonStyle(
            color=ACCENT,
            side=ft.BorderSide(1, ACCENT),
            shape=ft.RoundedRectangleBorder(radius=999),
        ),
    )
