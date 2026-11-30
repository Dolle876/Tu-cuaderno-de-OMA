#!/usr/bin/env python3
"""Genera catalogo.json con problemas de varias olimpiadas.

Instalación (una sola vez, en la terminal):
    pip install requests beautifulsoup4 pypdf

Uso:
    python generar_catalogo.py --listar          # muestra qué archivos encontró y cómo los clasificó
    python generar_catalogo.py                   # descarga todo y genera catalogo.json
    python generar_catalogo.py --fuente Mayo     # solo las olimpiadas cuyo nombre contenga "Mayo"

Fuentes: archivo de enunciados de la OMA (se clasifica cada link por su nombre) + PDF oficiales
de la IMO + lo que agregues a EXTRAS. El texto sale crudo (sin LaTeX ni figuras).
"""
import hashlib, io, json, os, re, sys, time
from urllib.parse import urljoin, unquote
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

INDICE = "https://www.oma.org.ar/enunciados/"
IMO_URL = "https://www.imo-official.org/assets/documents/problems/{y}/{y}_{l}.pdf"
IMO_AÑOS = range(1959, 2027)
# Agregá acá lo que quieras: (nombre de la olimpiada, año, url de PDF/HTML). Ej. IGO, Torneo de las Ciudades.
EXTRAS = [
    # ("IGO", 2023, "https://..."),
]
# (regex sobre el nombre del archivo, olimpiada, ¿tiene niveles?) — el primero que coincide gana.
CATEGORIAS = [
    (r"sel.{0,3}ibero|ibero.{0,10}sel", "Selectivo Iberoamericana (Arg)", False),
    (r"sel.{0,3}cono|cono.{0,10}sel", "Selectivo Cono Sur (Arg)", False),
    (r"sel.{0,3}imo|imo.{0,10}sel", "Selectivo IMO (Arg)", False),
    (r"pretorneo|ciudades|tdc|toc", "Torneo de las Ciudades", False),
    (r"\bigo\b|geometr", "IGO", False),
    (r"rioplat", "Olimpiada Rioplatense", True),
    (r"pacifico|pac[ií]fico|cuenca", "Cuenca del Pacífico", False),
    (r"ibero|oim", "Iberoamericana", False),
    (r"cono|\bcs\d", "Cono Sur", False),
    (r"mayo", "Olimpiada de Mayo", True),
    (r"nacional.{0,3}oma|oma\d{1,2}nac", "OMA Nacional", True),
]
EXCLUIR = re.compile(r"invitaci|^inv|informaci|resultado|soluci|criterio|folleto|sponsor|autoriz|calendario", re.I)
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
    elif url.lower().endswith((".htm", ".html")):
        r.encoding = r.apparent_encoding; t = BeautifulSoup(r.text, "html.parser").get_text("\n")
    else: raise ValueError("formato no soportado (.doc u otro)")
    open(f, "w", encoding="utf-8").write(t); return t

def dividir(texto, niveles):
    """{nivel: [(n, texto)]}. Nivel 0 = sin niveles. Exige numeración correlativa."""
    res, nivel, ult, cur = {}, (None if niveles else 0), 0, None
    for lin in texto.splitlines():
        m = NIVEL.search(lin)
        if m and niveles and len(lin) < 60:
            nivel, ult, cur = NUM[m.group(1).upper()], 0, None; continue
        if nivel is None or (RUIDO.search(lin) and len(lin) < 90): continue
        m = INICIO.match(lin)
        if m and int(m.group(1)) == ult + 1:
            ult = int(m.group(1)); cur = (ult, [m.group(2).strip()] if m.group(2) else []); res.setdefault(nivel, []).append(cur); continue
        if cur is not None and lin.strip(): cur[1].append(lin.strip())
    return {k: [(n, re.sub(r"\s+", " ", " ".join(t)).strip()) for n, t in v] for k, v in res.items()}

def anio_de(s):
    m = re.search(r"(19|20)\d{2}", s)
    if m: return int(m.group())
    m = re.search(r"oma(\d{1,2})nac", s, re.I)
    return 1983 + int(m.group(1)) if m else 0

def clasificar(url):
    nom = unquote(url).rsplit("/", 1)[-1]
    if EXCLUIR.search(nom) or not nom.lower().endswith((".pdf", ".htm", ".html")): return None
    for pat, olim, niv in CATEGORIAS:
        if re.search(pat, nom, re.I): return olim, niv, anio_de(nom)
    return None

def descubrir():
    """Lee el índice y, si hay subpáginas, también las recorre (hasta 80)."""
    H = {"User-Agent": "Mozilla/5.0"}
    vistas, cola, res = set(), [INDICE], []
    while cola and len(vistas) < 80:
        pag = cola.pop(0)
        if pag in vistas: continue
        vistas.add(pag)
        try: soup = BeautifulSoup(requests.get(pag, timeout=60, headers=H).text, "html.parser")
        except Exception as e: print("No pude leer", pag, e); continue
        for a in soup.find_all("a", href=True):
            u = urljoin(pag, a["href"]).split("#")[0]
            if u in vistas or any(u == r[0] for r in res): continue
            c = clasificar(u)
            if c: res.append((u, c))
            elif u.lower().endswith((".htm", ".html", "/")) and "oma.org.ar" in u and "enunciados" in unquote(u).lower(): cola.append(u)
            elif u.lower().endswith((".pdf", ".htm", ".html", ".doc")): res.append((u, None))
    print(len(vistas), "páginas recorridas")
    return sorted(res)

def main():
    filtro = sys.argv[sys.argv.index("--fuente") + 1].lower() if "--fuente" in sys.argv else ""
    trabajos = []  # (olimpiada, niveles, año, url)
    try:
        for u, c in descubrir():
            if c: trabajos.append((c[0], c[1], c[2], u))
            elif "--listar" in sys.argv and u.lower().endswith((".pdf", ".htm", ".html", ".doc")): print("   sin clasificar:", unquote(u))
    except Exception as e:
        print("No pude leer el índice de la OMA:", e)
    trabajos += [(n, False, a, u) for n, a, u in EXTRAS]
    trabajos += [("IMO", False, y, IMO_URL.format(y=y, l=l)) for y in IMO_AÑOS for l in ("spa",)]
    trabajos = [t for t in trabajos if filtro in t[0].lower()]
    if "--listar" in sys.argv:
        for t in sorted(trabajos, key=lambda t: (t[0], t[2])): print(f"{t[0]:34} {t[2]}  {unquote(t[3])}")
        print(len(trabajos), "archivos"); return
    cat, fallos = {}, []
    for olim, niv, anio, url in trabajos:
        try:
            try: texto = get(url)
            except Exception:
                if olim != "IMO": raise
                texto = get(url.replace("_spa.pdf", "_eng.pdf"))   # si no hay español, inglés
            for k, probs in dividir(texto, niv).items():
                nombre = f"{olim} · Nivel {k}" if niv else olim
                d = cat.setdefault(nombre, {})
                for n, t in probs:
                    if len(t) > 20: d[(anio, n)] = t
            print("ok  ", olim, anio)
        except Exception as e:
            fallos.append((olim, anio, url)); print("FALLÓ", olim, anio, "->", e)
    out = {"olimpiadas": [{"nombre": n, "problemas": [{"anio": a, "n": k, "texto": t} for (a, k), t in sorted(d.items())]} for n, d in sorted(cat.items())]}
    json.dump(out, open("catalogo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\ncatalogo.json listo:", {o["nombre"]: len(o["problemas"]) for o in out["olimpiadas"]})
    if fallos: print(len(fallos), "archivos fallaron (probablemente no existen con ese nombre); revisá con --listar")

if __name__ == "__main__":
    main()
