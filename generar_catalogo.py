#!/usr/bin/env python3
"""Genera catalogo.json a partir de los enunciados del Certamen Nacional de la OMA.

Uso:
    pip install requests beautifulsoup4 pypdf
    python generar_catalogo.py            # descarga y genera catalogo.json
    python generar_catalogo.py --listar   # solo muestra los archivos que encontró

El texto sale "crudo" (los PDF no guardan LaTeX): las fórmulas hay que revisarlas
a mano y envolverlas en $...$ desde la app. Las figuras no se incluyen.
"""
import io, json, re, sys
from urllib.parse import urljoin, unquote
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

INDICE = "https://www.oma.org.ar/enunciados/"
# Archivos del Certamen Nacional: "Nacional OMA 2023.pdf", "oma22nac.htm", etc.
PATRON = re.compile(r"(nacional[ _%20]*oma[ _%20]*\d{4}|oma\d{1,2}nac)", re.I)
NIVEL = re.compile(r"\b(PRIMER|SEGUNDO|TERCER)\s+NIVEL\b", re.I)
RUIDO = re.compile(r"(ESCRIBIR EN LA HOJA|CERTAMEN|OLIMP[IÍ]ADA MATEM|PRIMER D[IÍ]A|SEGUNDO D[IÍ]A|^\s*$|APELLIDO|NOMBRES|DNI|ESCUELA|LOCALIDAD)", re.I)
INICIO = re.compile(r"^\s*\**\s*(?:Problema\s+)?(\d{1,2})\s*\**\s*[.)\-:]?\**\s*(.*)$", re.I)
ROMANOS = {"PRIMER": 1, "SEGUNDO": 2, "TERCER": 3}

def anio_de(url):
    s = unquote(url)
    m = re.search(r"(19|20)\d{2}", s)
    if m: return int(m.group())
    m = re.search(r"oma(\d{1,2})nac", s, re.I)
    return 1983 + int(m.group(1)) if m else 0

def texto_de(url):
    r = requests.get(url, timeout=60); r.raise_for_status()
    if url.lower().endswith(".pdf"):
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
    if url.lower().endswith((".htm", ".html")):
        r.encoding = r.apparent_encoding
        return BeautifulSoup(r.text, "html.parser").get_text("\n")
    raise ValueError("formato no soportado (.doc): " + url)

def dividir(texto):
    """Devuelve {nivel: [(n, texto), ...]} exigiendo numeración correlativa por nivel."""
    res, nivel, ult, cur = {}, 0, 0, None
    for lin in texto.splitlines():
        m = NIVEL.search(lin)
        if m:
            nivel = ROMANOS[m.group(1).upper()]; ult = 0; cur = None; continue
        if not nivel or RUIDO.search(lin): 
            if cur is not None and lin.strip(): cur[1].append(lin.strip())
            continue
        m = INICIO.match(lin)
        if m and int(m.group(1)) == ult + 1 and (lin.lower().lstrip(" *").startswith("problema") or m.group(2) or True):
            ult = int(m.group(1)); cur = (ult, [m.group(2).strip()] if m.group(2) else [])
            res.setdefault(nivel, []).append(cur); continue
        if cur is not None and lin.strip(): cur[1].append(lin.strip())
    return {k: [(n, re.sub(r"\s+", " ", " ".join(t)).strip()) for n, t in v] for k, v in res.items()}

def main():
    soup = BeautifulSoup(requests.get(INDICE, timeout=60).text, "html.parser")
    urls = sorted({urljoin(INDICE, a["href"]) for a in soup.find_all("a", href=True) if PATRON.search(unquote(a["href"]))})
    print(f"{len(urls)} archivos encontrados")
    if "--listar" in sys.argv:
        print("\n".join(urls)); return
    por_nivel = {1: [], 2: [], 3: []}
    for u in urls:
        try:
            anio = anio_de(u)
            for niv, probs in dividir(texto_de(u)).items():
                por_nivel[niv] += [{"anio": anio, "n": n, "texto": t} for n, t in probs if len(t) > 20]
            print("ok  ", anio, u)
        except Exception as e:
            print("FALLÓ", u, "->", e)
    nombres = {1: "OMA Nacional · Nivel 1", 2: "OMA Nacional · Nivel 2", 3: "OMA Nacional · Nivel 3"}
    cat = {"olimpiadas": [{"nombre": nombres[k], "problemas": v} for k, v in por_nivel.items() if v]}
    with open("catalogo.json", "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print("catalogo.json listo:", {o["nombre"]: len(o["problemas"]) for o in cat["olimpiadas"]})

if __name__ == "__main__":
    main()
