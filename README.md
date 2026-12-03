# ConfrontaPrezzi — app mobile in Python (Flet)

Scrivi un prodotto e ottieni:

- **prezzi da tutti gli store** di Google Shopping Italia (+ eBay, facoltativo)
- **grafico dell'andamento del prezzo** (storico locale + Keepa per Amazon.it, facoltativo)
- **classifica di convenienza** con punteggio 0–100 e **link** a ogni store
- **articoli simili** con prezzo entro ±10/25/40% dall'offerta migliore

Tutto gira sul telefono: nessun server da pagare. Senza chiavi parte in **modalità demo**.

---

## 1. Provarla sul PC

Serve Python 3.10 o superiore.

```bash
cd confrontaprezzi-app
python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux/Mac:  source .venv/bin/activate
pip install flet[all] flet-charts certifi
flet run                # finestra desktop
flet run --web          # oppure nel browser
```

Poi apri le **Impostazioni** (icona ingranaggio in alto a destra) e incolla la chiave SerpAPI.

## 2. Generare l'APK per Android

1. Installa **Android Studio** (porta con sé Java e Android SDK: Flet li trova da solo).
2. Dalla cartella del progetto:
   ```bash
   flet build apk
   ```
   La prima volta scarica Flutter e i componenti necessari: ci vuole un po'.
3. Trovi gli APK in `build/apk/`. Con `split_per_abi` ne ottieni uno per architettura:
   per i telefoni moderni usa quello **arm64-v8a**.
4. Copia l'APK sul telefono e aprilo. Android chiederà di consentire l'installazione da
   "origini sconosciute" per l'app con cui lo apri (File, Drive, Telegram…).

Per il Play Store invece serve `flet build aab` (account sviluppatore Google: 25 $ una tantum).
Per iPhone: `flet build ipa`, ma servono un Mac e l'account Apple Developer.

## 3. Chiavi API (si inseriscono dentro l'app)

| Servizio | A cosa serve | Costo |
|---|---|---|
| [SerpAPI](https://serpapi.com) | Prezzi da tutti gli store (Google Shopping) | 100 ricerche/mese gratis — **obbligatoria** |
| [eBay Developers](https://developer.ebay.com) | Offerte eBay Italia | Gratis — facoltativa |
| [Keepa](https://keepa.com/#!api) | Storico prezzi Amazon.it dei mesi passati | A pagamento — facoltativa |

Le chiavi restano salvate solo nel database dell'app sul telefono.
**Non distribuire l'APK con le tue chiavi dentro**: chi la usa inserisce le proprie.

## Come funziona

- **Storico:** ogni ricerca salva il prezzo migliore di ogni store (un punto al giorno). Il grafico
  si riempie man mano che ricerchi lo stesso prodotto; le ricerche recenti compaiono come chip sotto
  la barra. Con Keepa vedi subito i mesi passati di Amazon.
- **Classifica:** 70% prezzo totale (prezzo + spedizione), 20% stelle, 10% n. recensioni.
  Le offerte sotto il 35% della mediana vengono scartate (accessori, ricambi).
- **Articoli simili:** riusa la ricerca principale + una ricerca "allargata" senza modello, capacità
  e colore; scarta il prodotto stesso, raggruppa lo stesso articolo su più store.
- **Cache 6 ore:** ripetere una ricerca o cambiare fascia non consuma ricerche SerpAPI.

## Struttura

```
pyproject.toml        configurazione Flet (nome app, icona, opzioni Android)
src/main.py           interfaccia
src/ui/theme.py       colori e stili (niente stili sparsi nel codice)
src/core/             logica: fonti prezzi, classifica, simili, storico SQLite, cache
src/assets/icon.png   icona dell'app
tests/test_core.py    test della logica:  python tests/test_core.py
```
