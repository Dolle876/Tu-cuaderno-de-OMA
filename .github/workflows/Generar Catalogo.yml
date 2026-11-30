#!/usr/bin/env python3
"""Genera catalogo.json con TODO el archivo de enunciados de la OMA (OMA, Ñandú, internacionales, etc.).

El archivo de la OMA (oma.org.ar/enunciados) se arma con JavaScript, por eso se usa un navegador
automático (Playwright) para "ver" la página como la ve una persona y juntar los links.

Instalación (la hace sola GitHub Actions; en tu compu sería):
    pip install requests beautifulsoup4 pypdf playwright && playwright install chromium

Uso:
    python generar_catalogo.py --listar          # solo muestra los archivos encontrados y cómo los clasificó
    python generar_catalogo.py                   # descarga y genera catalogo.json
    python generar_catalogo.py --fuente Mayo     # solo olimpiadas cuyo nombre contenga "Mayo"
    python generar_catalogo.py --imo-oficial     # además baja la IMO desde imo-official.org
"""
import hashlib, io, json, os, re, sys, time
from urllib.parse import urljoin, unquote
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

INDICE = "https://www.oma.org.ar/enunciados/index.htm"
DOCS = (".pdf", ".htm", ".html")
IMO_URL = "https://www.imo-official.org/assets/documents/problems/{y}/{y}_{l}.pdf"
EXTRAS = []   # (olimpiada, año, url) para agregar cosas a mano
# Olimpiadas "de afuera" (el primero que coincide gana). Lo que no encaje acá se clasifica por instancia o por el texto del link.
CATEGORIAS = [
    (r"sel.{0,3}ibero|ibero.{0,10}sel", "Selectivo Iberoamericana (Arg)"),
    (r"sel.{0,3}cono|cono.{0,10}sel", "Selectivo Cono Sur (Arg)"),
    (r"sel.{0,3}imo|imo.{0,10}sel", "Selectivo IMO (Arg)"),
    (r"pretorneo|ciudades|tdc", "Torneo de las Ciudades"),
    (r"\bigo\b|geometr", "IGO"),
    (r"rioplat", "Olimpiada Rioplatense"),
    (r"pagmo", "PAGMO"),
    (r"apmo|pac[ií]fico|cuenca", "Cuenca del Pacífico"),
    (r"canguro|kanguro", "Canguro"),
    (r"mateclub", "Mateclubes"),
    (r"universitaria", "Ibero Universitaria"),
    (r"ibero|oim", "Iberoamericana"),
    (r"cono|\bcs\d", "Cono Sur"),
    (r"\bimo\b|internacional", "IMO"),
    (r"(^|[^a-z])may\d*|mayo", "Olimpiada de Mayo"),
]
INSTANCIAS = [(r"nacional|nac\b", "Nacional"), (r"regional|\breg", "Regional"), (r"zonal|zon\b", "Zonal"),
              (r"intercolegial|interescolar|inter\b|\bint\b", "Intercolegial / Interescolar"), (r"colegial|escolar", "Colegial / Escolar")]
EXCLUIR = re.compile(r"invitaci|^inv|informaci|resultado|soluci|criterio|folleto|sponsor|autoriz|calendario|reglamento|programa", re.I)
NIVEL = re.compile(r"\b(PRIMER|SEGUNDO|TERCER)\s+NIVEL\b", re.I)
NUM = {"PRIMER": 1, "SEGUNDO": 2, "TERCER": 3}
INICIO = re.compile(r"^\s*\**\s*(?:Problem[a]?\s+)?(\d{1,2})\s*\**\s*[.)\-:]?\**\s*(.*)$", re.I)
RUIDO = re.compile(r"(ESCRIBIR EN LA HOJA|CERTAMEN|OLIMP[IÍ]ADA|PRIMER D[IÍ]A|SEGUNDO D[IÍ]A|APELLIDO|NOMBRES|DNI|ESCUELA|LOCALIDAD|"
                   r"Duraci[oó]n|Cada problema vale|No puedes|Justifica|Language|Idioma|Each problem|Time:|Tiempo|^\s*(Day|D[ií]a)\s*\d|"
                   r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo))", re.I)
CACHE = "cache"

def get(url):
    os.makedirs(CACHE, exist_ok=True)
    f = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest())
    if os.path.exists(f): return open(f, encoding="utf-8").read()
    r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"}); r.raise_for_status(); time.sleep(0.3)
    if url.lower().endswith(".pdf"):
        t = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
    else:
        r.encoding = r.apparent_encoding; s = BeautifulSoup(r.text, "html.parser")
        for im in s.find_all("img"):   # las fórmulas de las páginas viejas son imágenes: se dejan como [img:URL]
            if im.get("src"): im.replace_with(f" [img:{urljoin(url, im['src'])}] ")
        t = s.get_text("\n")
    open(f, "w", encoding="utf-8").write(t); return t

def dividir(texto):
    """{nivel: [(n, texto)]}; nivel 0 = documento sin niveles. Detecta los niveles solo."""
    L = texto.splitlines()
    niveles = any(NIVEL.search(l) and len(l) < 80 for l in L)
    res, nivel, ult, cur = {}, (None if niveles else 0), 0, None
    for lin in L:
        m = NIVEL.search(lin)
        if m and niveles and len(lin) < 80:
            nivel, ult, cur = NUM[m.group(1).upper()], 0, None; continue
        if nivel is None or (RUIDO.search(lin) and len(lin) < 90): continue
        m = INICIO.match(lin)
        if m:
            n, explicito = int(m.group(1)), bool(re.match(r"\s*\**\s*Problem", lin, re.I))
            if n == ult + 1 or (explicito and n <= 20):
                ult = n; cur = (n, [m.group(2).strip()] if m.group(2) else []); res.setdefault(nivel, []).append(cur); continue
        if cur is not None and lin.strip(): cur[1].append(lin.strip())
    return {k: [(n, re.sub(r"\s+", " ", " ".join(t)).strip()) for n, t in v] for k, v in res.items()}

def anio_de(nom, texto=""):
    for s in (nom, texto):
        m = re.search(r"(19|20)\d{2}", s)
        if m: return int(m.group())
    m = re.search(r"oma(\d{1,2})[a-z]{3}", nom, re.I)
    if m: return 1983 + int(m.group(1))
    m = re.search(r"(?:^|[^a-z])may(\d{1,2})\.", nom, re.I)       # may8.htm = 8.ª Olimpiada de Mayo = 2002
    return 1994 + int(m.group(1)) if m else 0

def clasificar(url, texto=""):
    nom = unquote(url).rsplit("/", 1)[-1]
    if EXCLUIR.search(nom) or not nom.lower().endswith(DOCS): return None
    s = (nom + " " + texto).lower()
    for pat, olim in CATEGORIAS:
        if re.search(pat, s): return olim, anio_de(nom, texto)
    base = "Ñandú" if re.search(r"ñ|nandu|ñandú", s) else "OMA"
    for pat, inst in INSTANCIAS:
        if re.search(pat, s): return f"{base} {inst}", anio_de(nom, texto)
    g = re.sub(r"(19|20)\d{2}|\d+|[°ºª_\-.]|enunciados?( de)?|\.(pdf|htm|html)", " ", texto or nom.rsplit(".", 1)[0], flags=re.I)
    g = re.sub(r"\s+", " ", g).strip().title()
    return (g or "Otros"), anio_de(nom, texto)

def descubrir():
    """Abre las páginas con un navegador real (el archivo se arma con JavaScript) y junta los links a enunciados."""
    from playwright.sync_api import sync_playwright
    docs, vistas, cola = {}, set(), [INDICE]
    with sync_playwright() as p:
        br = p.chromium.launch(); pg = br.new_page()
        pg.on("response", lambda r: print("   [json]", r.url) if "json" in (r.headers.get("content-type") or "") else None)
        while cola and len(vistas) < 40:
            u = cola.pop(0)
            if u in vistas: continue
            vistas.add(u); print("página:", u)
            try: pg.goto(u, wait_until="networkidle", timeout=60000)
            except Exception as e: print("   no cargó:", e); continue
            for _ in range(6): pg.mouse.wheel(0, 6000); pg.wait_for_timeout(400)
            for href, txt in pg.eval_on_selector_all("a[href]", "els=>els.map(e=>[e.href,(e.innerText||'').trim()])"):
                href = href.split("#")[0]; low = unquote(href).lower()
                if "oma.org.ar" not in low: continue
                if low.endswith(DOCS) and "enunciados" in low:
                    if href not in docs or not docs[href]: docs[href] = txt
                elif "/contents/paginas/" in low or low.endswith("/enunciados/index.htm"): cola.append(href)
        br.close()
    print(len(vistas), "páginas recorridas,", len(docs), "documentos encontrados")
    return docs

def main():
    filtro = sys.argv[sys.argv.index("--fuente") + 1].lower() if "--fuente" in sys.argv else ""
    trabajos = []   # (olimpiada, año, url)
    docs = descubrir()
    with open("links_encontrados.txt", "w", encoding="utf-8") as f:
        for u, t in sorted(docs.items()):
            c = clasificar(u, t); f.write(f"{c}\t{t!r}\t{unquote(u)}\n")
            if c: trabajos.append((c[0], c[1], u))
    trabajos += list(EXTRAS)
    if "--imo-oficial" in sys.argv: trabajos += [("IMO (oficial)", y, IMO_URL.format(y=y, l="eng")) for y in range(1959, 2027)]
    trabajos = [t for t in trabajos if filtro in t[0].lower()]
    if "--listar" in sys.argv:
        for t in sorted(trabajos, key=lambda t: (t[0], t[1])): print(f"{t[0]:36} {t[1]}  {unquote(t[2])}")
        print(len(trabajos), "archivos"); return
    cat, fallos = {}, []
    for olim, anio, url in trabajos:
        try:
            for k, probs in dividir(get(url)).items():
                nombre = f"{olim} · Nivel {k}" if k else olim
                d = cat.setdefault(nombre, {})
                for n, t in probs:
                    if len(t) > 20: d[(anio, n)] = t
            print("ok  ", olim, anio)
        except Exception as e:
            fallos.append((olim, anio, url)); print("FALLÓ", olim, anio, unquote(url), "->", e)
    out = {"olimpiadas": [{"nombre": n, "problemas": [{"anio": a, "n": k, "texto": t} for (a, k), t in sorted(d.items())]} for n, d in sorted(cat.items()) if d]}
    json.dump(out, open("catalogo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\ncatalogo.json listo:"); [print("  ", o["nombre"], len(o["problemas"])) for o in out["olimpiadas"]]
    if fallos: print(len(fallos), "archivos fallaron o no tenían problemas legibles (los .doc no se leen)")

if __name__ == "__main__":
    main()
