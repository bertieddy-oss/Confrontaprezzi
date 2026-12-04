"""ConfrontaPrezzi — app mobile (Flet). Avvio sul PC: `flet run`  ·  APK: `flet build apk`."""

import asyncio
import math
import os
from datetime import datetime

import flet as ft
import flet_charts as fch

from core.service import PriceService
from core.store import Store
from ui import theme as T

DATA_DIR = os.getenv("FLET_APP_STORAGE_DATA") or os.path.join(os.path.dirname(__file__), "storage")


def nice_step(raw: float) -> float:
    """Arrotonda un passo a 1, 2, 5 × 10^n (etichette leggibili sugli assi)."""
    if raw <= 0:
        return 1
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if raw <= m * mag:
            return m * mag
    return 10 * mag


class App:
    def __init__(self, page: ft.Page):
        self.page = page
        os.makedirs(DATA_DIR, exist_ok=True)
        self.store = Store(os.path.join(DATA_DIR, "confrontaprezzi.db"))
        self.service = PriceService(self.store)
        self.query = ""
        self.busy = False

        page.title = "ConfrontaPrezzi"
        page.theme_mode = ft.ThemeMode.DARK
        page.theme = page.dark_theme = T.app_theme()
        page.bgcolor = T.BG
        page.padding = 0
        page.appbar = ft.AppBar(
            title=ft.Row(
                [ft.Text("Confronta", weight=ft.FontWeight.BOLD), ft.Text("Prezzi", weight=ft.FontWeight.BOLD, color=T.ACCENT)],
                spacing=0,
            ),
            bgcolor=T.BG,
            actions=[ft.IconButton(ft.Icons.SETTINGS_OUTLINED, tooltip="Impostazioni", on_click=self.open_settings)],
        )

        # --- ricerca ---
        self.q = ft.TextField(
            hint_text="es. iPhone 16 128GB, Dyson V15…",
            expand=True,
            filled=True,
            border_radius=T.RADIUS,
            prefix_icon=ft.Icons.SEARCH,
            on_submit=self.on_search,
            max_length=150,
            counter="",
        )
        self.search_btn = ft.IconButton(
            ft.Icons.ARROW_FORWARD, on_click=self.on_search, bgcolor=T.ACCENT, icon_color=T.ON_ACCENT, tooltip="Cerca"
        )
        self.recent = ft.Row(wrap=True, spacing=6, run_spacing=6)

        # --- stato ---
        self.status_ring = ft.ProgressRing(width=18, height=18, stroke_width=2, color=T.ACCENT)
        self.status_text = ft.Text(color=T.TEXT)
        self.status = ft.Container(
            content=ft.Row([self.status_ring, self.status_text], spacing=10),
            bgcolor=T.PANEL, border_radius=T.RADIUS, padding=14, visible=False,
        )
        self.demo_banner = ft.Container(
            content=ft.Text(
                "Modalità DEMO: dati di esempio. Inserisci la chiave SerpAPI nelle Impostazioni (icona in alto a destra) per i prezzi reali.",
                color=T.ACCENT, size=13,
            ),
            border=ft.Border.all(1, T.ACCENT), border_radius=T.RADIUS, padding=12, visible=False,
        )
        self.warnings = ft.Column(spacing=2)

        # --- risultati ---
        self.summary = ft.ResponsiveRow(spacing=T.GAP, run_spacing=T.GAP)
        self.chart_note = T.muted("")
        self.chart_box = ft.Container(height=260)
        self.legend = ft.Row(wrap=True, spacing=12, run_spacing=4)
        self.ranking = ft.Column(spacing=0)
        self.filter_note = ft.Text(size=12, color=T.MUTED)
        self.strict = ft.Switch(
            label="Solo prodotti con tutte le caratteristiche cercate",
            value=True,
            active_color=T.ACCENT,
            label_text_style=ft.TextStyle(size=13, color=T.TEXT),
            on_change=self.on_strict,
        )

        self.tolerance = ft.SegmentedButton(
            segments=[ft.Segment("10", label="±10%"), ft.Segment("25", label="±25%"), ft.Segment("40", label="±40%")],
            selected=["25"],
            on_change=self.on_tolerance,
        )
        self.similar_btn = T.outline_button("Trova simili", on_click=self.on_similar, icon=ft.Icons.AUTO_AWESOME)
        self.similar_note = T.muted("Prodotti alternativi con un prezzo vicino all'offerta più conveniente.")
        self.similar_status = T.muted("", visible=False)
        self.similar_grid = ft.ResponsiveRow(spacing=T.GAP, run_spacing=T.GAP)

        self.results = ft.Column(
            [
                self.summary,
                T.card(T.title("Andamento prezzo"), self.chart_note, self.chart_box, self.legend),
                T.card(
                    T.title("Classifica di convenienza"),
                    T.muted("Punteggio: 70% prezzo totale, 20% valutazione, 10% n. recensioni"),
                    self.strict,
                    self.filter_note,
                    self.ranking,
                ),
                T.card(
                    T.title("Articoli simili"),
                    self.similar_note,
                    ft.Row([self.tolerance, self.similar_btn], wrap=True, spacing=10, run_spacing=8),
                    self.similar_status,
                    self.similar_grid,
                ),
            ],
            spacing=T.GAP,
            visible=False,
        )

        page.add(
            ft.SafeArea(
                ft.ListView(
                    [
                        ft.Row([self.q, self.search_btn], spacing=8),
                        self.recent,
                        self.status,
                        self.demo_banner,
                        self.warnings,
                        self.results,
                        T.muted("I prezzi possono variare: verifica sempre sullo store prima di acquistare.", size=11),
                    ],
                    spacing=T.GAP,
                    padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                ),
                expand=True,
            )
        )
        self.load_recent()

    # ================= ricerca =================

    def load_recent(self):
        self.recent.controls = [
            ft.Chip(label=ft.Text(q, size=12), on_click=lambda e, q=q: self.page.run_task(self.search, q))
            for q in self.store.tracked()
        ]
        self.page.update()

    def set_status(self, text: str = "", loading: bool = False, error: bool = False):
        self.status.visible = bool(text)
        self.status_ring.visible = loading
        self.status_text.value = text
        self.status_text.color = T.BAD if error else T.TEXT
        self.status.border = ft.Border.all(1, T.BAD) if error else None

    async def on_search(self, e=None):
        await self.search(self.q.value or "")

    async def search(self, q: str):
        q = q.strip()
        if not q or self.busy:
            return
        self.busy = True
        self.q.value = q
        self.search_btn.disabled = True
        self.results.visible = False
        self.warnings.controls.clear()
        self.set_status(f'Cerco "{q}" su tutti gli store…', loading=True)
        self.page.update()
        try:
            data = await asyncio.to_thread(self.service.search, q, self.strict.value)
            if not data["ranking"]:
                self.set_status("Nessuna offerta trovata. Prova con marca + modello.", error=True)
                return
            self.query = q
            self.set_status()
            self.render(data)
            self.load_recent()
        except Exception as ex:
            self.set_status(str(ex), error=True)
        finally:
            self.busy = False
            self.search_btn.disabled = False
            self.page.update()

    def render(self, data: dict):
        self.demo_banner.visible = data["demo"]
        self.warnings.controls = [
            ft.Row([ft.Icon(ft.Icons.WARNING_AMBER, size=16, color=T.ACCENT), ft.Text(w, size=12, color=T.ACCENT, expand=True)])
            for w in data["warnings"]
        ]
        s = data["summary"]
        self.summary.controls = [
            self.stat("Prezzo migliore", T.eur(s["min"]), "da " + s["best_store"], T.GOOD),
            self.stat("Media store", T.eur(s["avg"]), f'{s["stores"]} store confrontati'),
            self.stat("Più caro", T.eur(s["max"]), "prezzo + spedizione", T.BAD),
            self.stat("Risparmio max", T.eur(s["saving"]), "tra peggiore e migliore", T.GOOD),
        ]
        self.render_chart(data["history"], s)
        self.render_filter(data["filter"])
        self.ranking.controls = [self.rank_row(o) for o in data["ranking"]]
        self.reset_similar()
        self.results.visible = True

    def render_filter(self, f: dict):
        mode = f["mode"]
        if mode == "esatto":
            text, color = f"{f['kept']} offerte su {f['total']} corrispondono alla ricerca", T.MUTED
            if f["dropped"]:
                text += f" · {f['dropped']} scartate perché diverse (altra risoluzione, dimensione, Hz…)"
        elif mode == "allargato":
            text, color = (
                f"Poche offerte identiche: mostrate anche quelle che corrispondono solo in parte ({f['kept']} su {f['total']}). "
                "Controlla le caratteristiche nel titolo.",
                T.ACCENT,
            )
        elif mode == "tutto":
            text, color = "Nessuna offerta corrisponde davvero: mostrati tutti i risultati di Google Shopping.", T.ACCENT
        else:
            text, color = f"Filtro disattivato: mostrati tutti i {f['total']} risultati.", T.MUTED
        self.filter_note.value = text
        self.filter_note.color = color

    async def on_strict(self, e):
        # le ricerche sono in cache: cambiare filtro non consuma ricerche SerpAPI
        if self.query:
            await self.search(self.query)

    def stat(self, label: str, value: str, sub: str, color: str = T.TEXT) -> ft.Container:
        c = T.card(
            T.muted(label.upper(), size=11),
            ft.Text(value, size=22, weight=ft.FontWeight.BOLD, color=color),
            T.muted(sub, size=12),
            padding=14,
        )
        c.col = {"xs": 6, "md": 3}
        return c

    # ================= grafico =================

    def render_chart(self, hist: dict, summary: dict):
        series: list[tuple[str, list[dict], bool]] = []
        if hist.get("amazon") and hist["amazon"]["points"]:
            series.append(("Amazon.it (Keepa)", hist["amazon"]["points"], True))
        for store, pts in list(hist["stores"].items())[:6]:
            series.append((store, pts, False))

        all_pts = [p for _, pts, _ in series for p in pts]
        if len(all_pts) < 2:
            self.chart_note.value = (
                "Storico appena iniziato: si riempie ogni volta che cerchi questo prodotto. "
                "Con una chiave Keepa vedi subito i mesi passati di Amazon."
            )
            self.chart_box.content = ft.Container(
                content=T.muted("Nessun dato storico ancora"), alignment=ft.Alignment.CENTER
            )
            self.legend.controls = []
            return

        day = 86400
        x0 = min(p["t"] for p in all_pts) / day
        x1 = max(p["t"] for p in all_pts) / day
        y0 = min(p["p"] for p in all_pts)
        y1 = max(p["p"] for p in all_pts)
        pad = max((y1 - y0) * 0.1, 1)
        span_days = int(x1 - x0)

        self.chart_note.value = (
            f"Ultimi {max(1, min(hist['months'], -(-span_days // 30)))} mesi · prezzo minimo oggi {T.eur(summary['min'])}"
            if span_days >= 7
            else "Storico di pochi giorni: si riempie ogni volta che cerchi questo prodotto."
        )

        data_series = []
        self.legend.controls = []
        for i, (name, pts, stepped) in enumerate(series):
            color = T.SERIES[i % len(T.SERIES)]
            data_series.append(
                fch.LineChartData(
                    points=[
                        fch.LineChartDataPoint(
                            x=p["t"] / day - x0,
                            y=p["p"],
                            tooltip=f"{name}\n{datetime.fromtimestamp(p['t']):%d/%m} · {T.eur(p['p'])}",
                        )
                        for p in pts
                    ],
                    color=color,
                    stroke_width=2,
                    curved=not stepped,
                    prevent_curve_over_shooting=True,
                    step_direction=0 if stepped else None,
                    point=len(pts) < 15,
                )
            )
            self.legend.controls.append(
                ft.Row(
                    [ft.Container(width=10, height=10, bgcolor=color, border_radius=2), T.muted(name, size=12)],
                    spacing=6, tight=True,
                )
            )

        span = x1 - x0
        x_step = max(1, nice_step(span / 4))
        x_labels = [
            fch.ChartAxisLabel(value=k * x_step, label=T.muted(f"{datetime.fromtimestamp((x0 + k * x_step) * day):%d/%m}", size=10))
            for k in range(int(span // x_step) + 1)
        ]
        y_step = nice_step((y1 - y0 + 2 * pad) / 4)
        lo = (y0 - pad) // y_step * y_step
        hi = -((-(y1 + pad)) // y_step) * y_step
        y_labels = [
            fch.ChartAxisLabel(value=lo + k * y_step, label=T.muted(f"{lo + k * y_step:,.0f} €".replace(",", "."), size=10))
            for k in range(int(round((hi - lo) / y_step)) + 1)
        ]

        self.chart_box.content = fch.LineChart(
            data_series=data_series,
            min_x=0,
            max_x=x1 - x0,
            min_y=lo,
            max_y=hi,
            left_axis=fch.ChartAxis(labels=y_labels, label_size=56, label_spacing=y_step),
            bottom_axis=fch.ChartAxis(labels=x_labels, label_size=24, label_spacing=x_step),
            horizontal_grid_lines=fch.ChartGridLines(color=T.LINE, width=1, interval=y_step),
            tooltip=fch.LineChartTooltip(bgcolor=T.PANEL),
            expand=True,
        )

    # ================= classifica =================

    def rank_row(self, o: dict) -> ft.Container:
        medal = T.MEDALS.get(o["rank"])
        pos = ft.Container(
            content=ft.Text(str(o["rank"]), weight=ft.FontWeight.BOLD, color=T.ON_ACCENT if medal else T.TEXT),
            width=34, height=34, border_radius=17, bgcolor=medal or T.LINE, alignment=ft.Alignment.CENTER,
        )

        meta = []
        if o.get("shipping") == 0:
            meta.append(ft.Text("Spedizione gratis", size=12, color=T.GOOD))
        elif o.get("shipping"):
            meta.append(T.muted("+ " + T.eur(o["shipping"]) + " sped.", size=12))
        else:
            meta.append(T.muted("Spedizione n.d.", size=12))
        if o.get("rating"):
            meta.append(T.stars(o["rating"]))
        if o.get("reviews"):
            meta.append(T.muted(f"{o['reviews']:,} recensioni".replace(",", "."), size=12))

        info = ft.Column(
            [
                ft.Text(o["store"], weight=ft.FontWeight.BOLD, size=16, color=T.TEXT),
                T.muted(o["title"], max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Row(meta, wrap=True, spacing=12, run_spacing=2),
                ft.Row(
                    [
                        ft.ProgressBar(value=o["score"] / 100, width=120, bar_height=6, border_radius=3,
                                       color=T.GOOD if o["score"] >= 75 else T.ACCENT if o["score"] >= 50 else T.BAD,
                                       bgcolor=T.LINE),
                        T.muted(f"{o['score']}/100", size=12),
                    ],
                    spacing=8,
                ),
            ],
            spacing=3, expand=True,
        )

        price_parts = []
        if o.get("old_price") and o["old_price"] > o["price"]:
            price_parts.append(ft.Text(T.eur(o["old_price"]), size=12, color=T.MUTED,
                                       style=ft.TextStyle(decoration=ft.TextDecoration.LINE_THROUGH)))
        price_parts.append(ft.Text(T.eur(o["total"]), size=20, weight=ft.FontWeight.BOLD, color=T.TEXT))
        diff = (
            ft.Text("Il più economico", size=12, color=T.GOOD)
            if o["diff_from_best"] <= 0
            else ft.Text(f"+{T.eur(o['diff_from_best'])} sul migliore", size=12, color=T.BAD)
        )
        bottom = ft.Row(
            [
                ft.Column([ft.Row(price_parts, spacing=6, vertical_alignment=ft.CrossAxisAlignment.END), diff], spacing=0, expand=True),
                T.accent_button("Vai allo store", url=o["link"], icon=ft.Icons.OPEN_IN_NEW) if o.get("link") else ft.Container(),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        return ft.Container(
            content=ft.Column(
                [ft.Row([pos, info], vertical_alignment=ft.CrossAxisAlignment.START, spacing=12), bottom],
                spacing=8,
            ),
            padding=ft.Padding.symmetric(vertical=12),
            border=ft.Border.only(top=ft.BorderSide(1, T.LINE)) if o["rank"] > 1 else None,
        )

    # ================= articoli simili =================

    def reset_similar(self):
        self.similar_grid.controls = []
        self.similar_status.visible = False
        self.similar_note.value = "Prodotti alternativi con un prezzo vicino all'offerta più conveniente."

    async def on_tolerance(self, e):
        if self.similar_grid.controls or self.similar_status.visible:
            await self.on_similar()

    async def on_similar(self, e=None):
        if not self.query:
            return
        tol = int(self.tolerance.selected[0]) / 100
        self.similar_btn.disabled = True
        self.similar_status.visible = True
        self.similar_status.value = "Cerco alternative…"
        self.similar_grid.controls = []
        self.page.update()
        try:
            data = await asyncio.to_thread(self.service.similar, self.query, tol)
            if not data["items"]:
                self.similar_status.value = "Nessun articolo simile in questa fascia. Prova ad allargarla."
                return
            lo, hi = data["range"]
            self.similar_note.value = (
                f"Riferimento: {T.eur(data['target'])} ({data['best']['store']}) · fascia {T.eur(lo)} – {T.eur(hi)}"
            )
            self.similar_status.visible = False
            self.similar_grid.controls = [self.similar_card(it) for it in data["items"]]
        except Exception as ex:
            self.similar_status.value = str(ex)
        finally:
            self.similar_btn.disabled = False
            self.page.update()

    def similar_card(self, it: dict) -> ft.Container:
        if it.get("thumbnail"):
            img = ft.Image(
                src=it["thumbnail"], height=110, fit=ft.BoxFit.CONTAIN, border_radius=8,
                error_content=T.muted("Immagine non disponibile", size=11),
            )
            visual = ft.Container(content=img, bgcolor="#ffffff", border_radius=8, height=110, alignment=ft.Alignment.CENTER)
        else:
            visual = ft.Container(
                content=T.muted("Nessuna immagine", size=11), bgcolor=T.LINE, border_radius=8,
                height=110, alignment=ft.Alignment.CENTER,
            )

        d = it["diff"]
        if d == 0:
            diff = T.muted("Stesso prezzo", size=12)
        else:
            sign = "+" if d > 0 else "−"
            diff = ft.Text(f"{sign}{T.eur(abs(d))} ({sign}{abs(it['diff_pct'])}%)", size=12, color=T.BAD if d > 0 else T.GOOD)

        store = it["store"] + (f" +{it['store_count'] - 1} store" if it.get("store_count", 1) > 1 else "")
        meta = [T.muted(store, size=12)]
        if it.get("rating"):
            meta.append(T.stars(it["rating"]))

        c = ft.Container(
            content=ft.Column(
                [
                    visual,
                    ft.Text(it["title"], weight=ft.FontWeight.W_600, size=13, max_lines=2,
                            overflow=ft.TextOverflow.ELLIPSIS, color=T.TEXT),
                    ft.Text(T.eur(it["total"]), size=18, weight=ft.FontWeight.BOLD, color=T.TEXT),
                    diff,
                    ft.Row(meta, wrap=True, spacing=10),
                    T.accent_button("Vedi offerta", url=it["link"]) if it.get("link") else ft.Container(),
                ],
                spacing=6,
            ),
            bgcolor=T.BG, border=ft.Border.all(1, T.LINE), border_radius=12, padding=10,
        )
        c.col = {"xs": 6, "md": 4}
        return c

    # ================= impostazioni =================

    def open_settings(self, e=None):
        def field(label, key, help_text, secret=True):
            return ft.TextField(
                label=label, value=self.store.get(key), password=secret, can_reveal_password=secret,
                helper=help_text, dense=True, data=key,
            )

        fields = [
            field("Chiave SerpAPI", "serpapi_key", "Obbligatoria · 100 ricerche/mese gratis"),
            field("eBay Client ID", "ebay_client_id", "Facoltativo · developer.ebay.com", secret=False),
            field("eBay Client Secret", "ebay_client_secret", "Facoltativo"),
            field("Chiave Keepa", "keepa_key", "Facoltativa · storico Amazon.it"),
        ]
        months = ft.Dropdown(
            label="Mesi di storico nel grafico",
            value=self.store.get("history_months", "6") or "6",
            options=[ft.DropdownOption(key=m, text=f"{m} mesi") for m in ("3", "6", "12")],
            dense=True,
        )

        def save(_):
            for f in fields:
                self.store.set(f.data, (f.value or "").strip())
            self.store.set("history_months", months.value or "6")
            self.page.pop_dialog()
            self.page.show_dialog(ft.SnackBar(ft.Text("Impostazioni salvate")))
            if self.query:
                self.page.run_task(self.search, self.query)

        self.page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("Impostazioni"),
                content=ft.Column(
                    [*fields, months, T.muted("Le chiavi restano salvate solo su questo dispositivo.", size=11)],
                    tight=True, spacing=14, width=420,
                ),
                scrollable=True,
                actions=[
                    ft.TextButton("Annulla", on_click=lambda _: self.page.pop_dialog()),
                    T.accent_button("Salva", on_click=save),
                ],
            )
        )


def main(page: ft.Page):
    App(page)


if __name__ == "__main__":
    ft.run(main)
