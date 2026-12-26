#!/usr/bin/env python3
"""Actualizador diario gratuito (0 EUR) de noticias del sector para Tudó-Revilla, S.L.

Consulta feeds RSS públicos de Google News en español para Zaragoza, Aragón y España,
filtra únicamente noticias relevantes sobre administración de fincas, comunidades de
propietarios, propiedad horizontal y ayudas a la rehabilitación, y genera noticias.json.
"""

from __future__ import annotations

import email.utils
import html
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUTPUT_FILE = Path(__file__).resolve().parent.parent / "noticias.json"
MAX_AGE_DAYS = 14
MAX_PER_SCOPE = 3
MAX_TOTAL = 9

FEEDS = [
    (
        "Zaragoza",
        "Ayudas y Comunidades",
        '("comunidad de propietarios" OR "comunidades de vecinos" OR "rehabilitación viviendas" OR "administradores de fincas") Zaragoza',
    ),
    (
        "Aragón",
        "Normativa y Vivienda",
        '("comunidades de propietarios" OR "administradores de fincas" OR "ayudas rehabilitación" OR "rehabilitación energética" OR "Ley de Propiedad Horizontal") Aragón',
    ),
    (
        "España",
        "Propiedad Horizontal",
        '("Ley de Propiedad Horizontal" OR "comunidades de propietarios" OR "administradores de fincas") España',
    ),
]

RELEVANT_KEYWORDS = (
    "comunidad",
    "comunidades",
    "propietarios",
    "vecinos",
    "fincas",
    "propiedad horizontal",
    "rehabilitación",
    "ascensor",
    "alquiler",
    "turístic",
    "eficiencia energética",
    "subvencion",
    "ayudas",
    "morosidad",
    "derrama",
    "junta",
    "catastro",
    "ibi",
    "tasación",
    "hipoteca",
    "inmobiliari",
)

EXCLUDED_KEYWORDS = (
    "muere",
    "mueren",
    "fallece",
    "fallecen",
    "muerto",
    "asesinat",
    "homicidio",
    "crimen",
    "detenido",
    "detenida",
    "detenidos",
    "intoxicación",
    "herido",
    "herida",
    "puñalada",
    "agresión",
    "tiroteo",
    "atraco",
    "suceso",
    "cadáver",
    "fútbol",
    "real zaragoza",
)


def strip_html(text: str) -> str:
    clean = html.unescape(text or "")
    clean = re.sub(r"<[^>]+>", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def build_google_news_rss(query: str) -> str:
    q = urllib.parse.quote(f"{query} when:{MAX_AGE_DAYS}d")
    return f"https://news.google.com/rss/search?q={q}&hl=es&gl=ES&ceid=ES:es"


def fetch_rss(url: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; TudoRevillaNewsBot/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def is_relevant(title: str, summary: str) -> bool:
    haystack = f"{title} {summary}".lower()
    if any(bad in haystack for bad in EXCLUDED_KEYWORDS):
        return False
    return any(kw in haystack for kw in RELEVANT_KEYWORDS)


def parse_feed(ambito: str, categoria: str, query: str) -> list[dict]:
    items: list[dict] = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_AGE_DAYS)
    raw = fetch_rss(build_google_news_rss(query))
    root = ET.fromstring(raw)

    for node in root.findall("./channel/item"):
        raw_title = strip_html(node.findtext("title", ""))
        link = (node.findtext("link", "") or "").strip()
        pub_date_raw = node.findtext("pubDate", "")
        source_node = node.find("source")
        fuente = strip_html(source_node.text) if source_node is not None and source_node.text else "Prensa del sector"

        # Quitar el sufijo " - Fuente" del titular de Google News
        titulo = re.sub(r"\s+-\s+[^-]+$", "", raw_title).strip()
        if not titulo or not link:
            continue

        try:
            dt = email.utils.parsedate_to_datetime(pub_date_raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            dt = datetime.now(timezone.utc)

        if dt < cutoff:
            continue

        desc = strip_html(node.findtext("description", ""))
        # Si Google News solo repite el titular en description, generar un resumen sobrio
        if len(desc) < 40 or desc.lower().startswith(titulo.lower()[:35]):
            resumen = f"Noticia publicada por {fuente} de interés para propietarios y comunidades en {ambito}."
        else:
            resumen = desc[:210].rstrip(" ,;:") + ("..." if len(desc) > 210 else "")

        if not is_relevant(titulo, resumen):
            continue

        items.append(
            {
                "ambito": ambito,
                "categoria": categoria,
                "fecha": dt.strftime("%d/%m/%Y"),
                "timestamp": dt.isoformat(),
                "titulo": titulo,
                "resumen": resumen,
                "fuente": fuente,
                "url": link,
            }
        )

    items.sort(key=lambda x: x["timestamp"], reverse=True)
    return items[:MAX_PER_SCOPE]


def main() -> None:
    collected: list[dict] = []
    seen_titles: set[str] = set()

    for ambito, categoria, query in FEEDS:
        try:
            for item in parse_feed(ambito, categoria, query):
                key = re.sub(r"\W+", "", item["titulo"].lower())[:60]
                if key in seen_titles:
                    continue
                seen_titles.add(key)
                collected.append(item)
        except Exception as exc:
            print(f"[AVISO] No se pudo consultar {ambito}: {exc}")

    # Si hoy no se encontraron noticias nuevas, mantener el archivo anterior intacto
    if not collected:
        print("Sin noticias nuevas relevantes hoy. Se mantiene el listado actual.")
        return

    collected.sort(key=lambda x: x["timestamp"], reverse=True)
    noticias_limpias = [
        {k: v for k, v in item.items() if k != "timestamp"}
        for item in collected[:MAX_TOTAL]
    ]

    payload = {
        "actualizado": datetime.now(timezone.utc).strftime("%d/%m/%Y"),
        "noticias": noticias_limpias,
    }
    OUTPUT_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Actualizado {OUTPUT_FILE.name} con {len(noticias_limpias)} noticias.")


if __name__ == "__main__":
    main()
