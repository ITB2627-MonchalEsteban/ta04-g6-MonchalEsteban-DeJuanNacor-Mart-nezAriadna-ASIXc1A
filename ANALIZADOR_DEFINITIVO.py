import copy
import json
import re
import sys
import time
import unicodedata
import webbrowser
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from pathlib import Path
from lingua import Language, LanguageDetectorBuilder
from tqdm import tqdm

# Asegura soporte de bloques Unicode y colores en Windows / VS Code
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# --- CONFIGURACIÓN ---
ARCHIVO_ENTRADA = sys.argv[1] if len(sys.argv) > 1 else "incidencies.xml"
ARCHIVO_ACEPTADAS = "incidencias_aceptadas.xml"
ARCHIVO_DESCARTADAS = "incidencias_descartadas.xml"
ARCHIVO_WEB = "auditoria_incidencias.html"

ANIO_MINIMO = 2024
ANIO_MAXIMO = 2027

IDIOMAS_PERMITIDOS = {
    Language.SPANISH: ("es", "Español (Válido)"),
    Language.CATALAN: ("ca", "Catalán (Válido)"),
    Language.ENGLISH: ("en", "Inglés (Válido)"),
}

CODIGOS_IDIOMA = {
    Language.SPANISH: "ES",
    Language.CATALAN: "CA",
    Language.ENGLISH: "EN",
    Language.FRENCH: "FR",
    Language.GERMAN: "DE",
    Language.ITALIAN: "IT",
    Language.PORTUGUESE: "PT",
    Language.ROMANIAN: "RO",
    Language.POLISH: "PL",
    Language.DUTCH: "NL",
}

ETIQUETAS_EQUIPO = (
    "etiqueta_del_equipo_texto_corto_ejemplo_202500127",
    "cual_es_la_etiqueta_de_la_maquina_que_no_funciona",
)

RESPUESTAS_SIN_ETIQUETA = {
    "", "no", "no tiene", "no tengo", "no tinc", "no en te",
    "ninguna", "ninguno", "cap", "sin etiqueta", "sense etiqueta",
    "no se", "no lo se", "no ho se", "desconocida", "desconocido",
    "none", "null", "n/a", "na", "x"
}

ETIQUETAS_NOMBRE = (
    "cual_es_tu_nombre",
    "nombre",
    "nom",
    "nombre_completo",
    "nombre_y_apellidos",
)

ETIQUETAS_DIA_INCIDENCIA = (
    "cual_es_el_dia_de_incidencia",
    "dia_de_incidencia",
    "fecha_incidencia",
)

COLORES = [
    "\033[92m",  # Verde
    "\033[96m",  # Cian
    "\033[93m",  # Amarillo
    "\033[94m",  # Azul
    "\033[95m",  # Magenta
    "\033[91m",  # Rojo
    "\033[97m",  # Blanco brillante
]
RESET_COLOR = "\033[0m"

# ==============================================================================
# 0. LOGOTIPO DE EMPRESA (ASCII PARA TERMINAL Y SVG PARA WEB)
# ==============================================================================

def imprimir_logo_ascii():
    """Muestra el logotipo corporativo en arte ASCII bicolor en la terminal."""
    C = "\033[96m"   # Cian brillante (círculo izquierdo)
    B = "\033[94m"   # Azul corporativo (H inclinada derecha)
    R = "\033[0m"

    lineas = [
        f"           {C}.@@@@@@@@@@@@.{R}",
        f"        {C}.@@@@@@@@@@@@@@@@@@.{R}      {B}.######.      .######.{R}",
        f"      {C}.@@@@@@@@@@@@@@@@@@@@@{R}     {B}.#######      .#######{R}",
        f"     {C}.@@@@@@@@@      @@@@@@@@{R}    {B}########      ########{R}",
        f"    {C}.@@@@@@@@@        @@@@@@@{R}   {B}.########      ########{R}",
        f"    {C}@@@@@@@@@@        @@@@@@{R}    {B}#####################{R}",
        f"    {C}@@@@@@@@@@        @@@@@{R}    {B}.#####################{R}",
        f"    {C}.@@@@@@@@@        @@@@{R}     {B}########      ########{R}",
        f"     {C}.@@@@@@@@@      @@@@{R}     {B}.########      ########{R}",
        f"      {C}.@@@@@@@@@@@@@@@@@{R}      {B}########      ########'{R}",
        f"        {C}'@@@@@@@@@@@@@@{R}      {B}.########'    '#######'{R}",
        f"           {C}'@@@@@@@@@@{R}      {B}'########'      '#####'{R}",
    ]
    print()
    for linea in lineas:
        print(linea)
    print()


LOGO_SVG = """<svg viewBox="0 0 320 215" xmlns="http://www.w3.org/2000/svg" aria-label="Logo Empresa">
  <defs>
    <mask id="mask-circulo-oh">
      <rect width="320" height="215" fill="white"/>
      <circle cx="105" cy="112" r="34" fill="black"/>
      <polygon points="166,18 320,18 320,215 113,215" fill="black"/>
    </mask>
    <clipPath id="clip-h-oh">
      <path d="M 164 42 Q 168 25 186 25 L 204 25 L 188 86 L 234 86 L 246 42 Q 250 25 268 25 L 286 25 L 245 178 Q 241 195 223 195 L 205 195 L 222 128 L 176 128 L 158 195 L 116 195 Z"/>
    </clipPath>
  </defs>
  <circle cx="105" cy="112" r="92" fill="#00B2EE" mask="url(#mask-circulo-oh)"/>
  <g clip-path="url(#clip-h-oh)">
    <rect x="110" y="20" width="185" height="180" fill="#0076BE"/>
  </g>
</svg>"""


# ==============================================================================
# 1. DETECTOR DE IDIOMAS Y EXPRESIONES REGULARES PRECOMPILADAS
# ==============================================================================

detector = LanguageDetectorBuilder.from_languages(
    Language.SPANISH,
    Language.CATALAN,
    Language.ENGLISH,
    Language.FRENCH,
    Language.GERMAN,
    Language.ITALIAN,
    Language.PORTUGUESE,
    Language.ROMANIAN,
    Language.POLISH,
    Language.DUTCH,
).with_low_accuracy_mode().build()

RE_ETIQUETA_VALIDA = re.compile(r"^202\d{6}$")
RE_NOMBRE_CARACTERES = re.compile(r"^[a-zA-ZáéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·'\-\s]+$")
RE_SOLO_NUM_FECHA = re.compile(r"^(?=.*\d)[\d\-\/\:\.\s]+$")
RE_ID_TECNICO = re.compile(r"^[A-Z]{1,5}-\d+$", re.IGNORECASE)
RE_FECHA = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})")
RE_HORA = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?")

RE_ATAQUE_BD = re.compile(
    r"(?i)("
    r"'\s*(?:or|and)\s*['\d]+=['\d]+"
    r"|\bunion\s+(?:all\s+)?select\b"
    r"|\bselect\b.{1,40}\bfrom\b"
    r"|\b(?:drop|truncate|alter)\s+(?:table|database|schema)\b"
    r"|\binsert\s+into\b.{1,40}\bvalues\b"
    r"|\bdelete\s+from\b"
    r"|\bupdate\b.{1,30}\bset\b"
    r"|\bexec(?:\s|\()+xp_"
    r"|;\s*(?:drop|select|insert|delete|update|shutdown)\b"
    r"|/\*.*?\*/|'\s*--|<!(?:doctype|entity)\b|<\s*script\b|javascript\s*:"
    r")"
)

RE_JUEGOS_OCIO = re.compile(
    r"\b(?:"
    r"solitario|solitari|solitaire|buscaminas|minesweeper|freecell|carta\s+blanca|"
    r"pinball|mahjong|tetris|pac-?man|minecraft|fortnite|roblox|valorant|"
    r"league\s+of\s+legends|counter\s+strike|csgo|cs2|brawl\s+stars|clash\s+royale|"
    r"candy\s+crush|among\s+us|steam|epic\s+games|riot\s+games|netflix|spotify|"
    r"tiktok|instagram|twitch|youtube|pornhub|onlyfans"
    r")\b",
    re.IGNORECASE,
)

RE_BINARIO = re.compile(r"(?:\b[01]{8}\b\s*){2,}|\b[01]{16,}\b")
RE_MORSE = re.compile(r"(?:^|\s)(?:[.-]{1,6}(?:\s+|/)){2,}[.-]{1,6}(?:\s|$)")
RE_CAJAS = re.compile(r"[\u2500-\u259F]")
RE_SIMBOLOS_REP = re.compile(r"([_/\\|*#=~-]{4,})")
RE_NO_LETRAS = re.compile(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·\s.,;:¿?¡!()"-]')

RE_CARACTERES_AJENOS = re.compile(
    r"[^\x00-\x7F"
    r"áéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·"
    r"¿¡€°ªº«»“”‘’—–…\s]"
)

RE_REP_CARACTER = re.compile(r"(.)\1{3,}")
RE_PALABRAS_LATINAS = re.compile(r"[a-záéíóúüñàèòïç]{2,}")
RE_5_CONSONANTES = re.compile(r"[bcdfghjklmnñpqrstvwxyz]{5,}")
RE_SOLO_PALABRAS = re.compile(r"[^a-zA-ZáéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·\s]")

RE_FRANCES_CORTO = re.compile(
    r"\b(je|ne|pas|avec|dans|pour|sont|mon|mes|ordinateur|écran|problème|fonctionne|marche|devenu|bleu|merci|bonjour|chez)\b"
)
RE_ALEMAN_CORTO = re.compile(
    r"\b(ich|habe|ein|eine|nicht|und|das|ist|mein|drucker|funktioniert|mit|bitte|danke|bildschirm)\b"
)
RE_ITALIANO_CORTO = re.compile(
    r"\b(ciao|grazie|perché|questo|questa|funziona|schermo|stampante|problema|anche|molto|sono)\b"
)
RE_PORTUGUES_CORTO = re.compile(
    r"\b(não|você|obrigado|obrigada|também|computador|impressora|funciona|tela|está|muito|meu)\b"
)

PATRONES_BASURA = (
    "lorem ipsum", "dolor sit amet", "consectetur adipiscing",
    "tempor incididunt", "labore et dolore", "aliqua", "asdf",
    "qwert", "zxcv", "hjkl", "prueba", "test test", "xxx"
)
PALABRAS_PRUEBA = {"asd", "qwe", "zxc", "aaa", "bbb", "test", "hola", "null", "none", "n/a"}
VOCALES = set("aeiouáéíóúàèòïü")


# ==============================================================================
# 2. FUNCIONES DE UTILIDAD Y FILTROS
# ==============================================================================

def limpiar_etiqueta(tag):
    return tag.split("}", 1)[-1] if "}" in tag else tag


def normalizar(texto):
    texto = texto.lower().strip()
    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


def preguntar_modo_web():
    """Pregunta al finalizar si se desea abrir el modo gráfico web."""
    while True:
        respuesta = input('Quieres ver el modo grafico web? (si o no): ').strip()
        respuesta_norm = normalizar(respuesta)
        if respuesta_norm in ("si", "s"):
            return True
        if respuesta_norm in ("no", "n"):
            return False
        print("Por favor, responde 'si' o 'no'.")


def es_campo_etiqueta(tag):
    tag_limpio = limpiar_etiqueta(tag).lower()
    return (
        tag_limpio in ETIQUETAS_EQUIPO
        or tag_limpio.startswith("cual_es_la_etiqueta_de_la_maquina_que_no_funciona")
    )


def es_campo_nombre(tag):
    return limpiar_etiqueta(tag).lower() in ETIQUETAS_NOMBRE


def es_campo_dia_incidencia(tag):
    tag_limpio = limpiar_etiqueta(tag).lower()
    return tag_limpio in ETIQUETAS_DIA_INCIDENCIA or "dia_de_incidencia" in tag_limpio


def es_etiqueta_valida(texto):
    if not texto:
        return True
    limpio = normalizar(texto).strip(" .,-_/")
    if limpio in RESPUESTAS_SIN_ETIQUETA:
        return True
    return bool(RE_ETIQUETA_VALIDA.match(texto.strip()))


def validar_nombre_completo(texto):
    nombre = texto.strip()
    if not nombre:
        return False, "Nombre vacío"
    if RE_ATAQUE_BD.search(nombre):
        return False, "Inyección BD / XSS"
    if any(ch.isdigit() for ch in nombre):
        return False, "Nombre con números no permitido"
    if not RE_NOMBRE_CARACTERES.match(nombre):
        return False, "Nombre con caracteres inválidos"
    partes = [p for p in nombre.split() if len(p.strip("'-·")) >= 2]
    if len(partes) < 2:
        return False, "Nombre incompleto (falta apellido)"
    return True, None


def es_codigo_o_ascii(texto):
    if RE_BINARIO.search(texto):
        return True, "Código binario no permitido"
    if RE_MORSE.search(texto):
        return True, "Código Morse no permitido"
    if texto.count("\n") >= 3 or RE_CAJAS.search(texto) or RE_SIMBOLOS_REP.search(texto):
        return True, "Arte ASCII / símbolos repetidos"
    limpio = texto.strip()
    if len(limpio) > 15:
        simbolos = len(RE_NO_LETRAS.findall(limpio))
        if (simbolos / len(limpio)) > 0.35:
            return True, "Exceso de símbolos / código"
    return False, None


def validar_fragmento(texto):
    texto_limpio = texto.strip()
    if len(texto_limpio) < 2:
        return True, None
    if RE_ATAQUE_BD.search(texto_limpio):
        return False, "Inyección BD / XSS"
    es_cod, motivo_cod = es_codigo_o_ascii(texto_limpio)
    if es_cod:
        return False, motivo_cod
    if RE_JUEGOS_OCIO.search(normalizar(texto_limpio)):
        return False, "Juegos / Ocio no permitido"
    if RE_CARACTERES_AJENOS.search(texto_limpio):
        return False, "Alfabeto / carácter no permitido"

    texto_lower = texto_limpio.lower()
    if texto_lower in PALABRAS_PRUEBA:
        return False, "Texto de relleno / prueba"
    if any(patron in texto_lower for patron in PATRONES_BASURA):
        return False, "Texto de relleno / Lorem ipsum"
    if RE_REP_CARACTER.search(texto_lower):
        return False, "Caracteres repetidos al azar"

    palabras = RE_PALABRAS_LATINAS.findall(texto_lower)
    letras_totales = "".join(palabras)
    if len(letras_totales) >= 5:
        vocales = sum(1 for c in letras_totales if c in VOCALES)
        ratio_vocales = vocales / len(letras_totales)
        if ratio_vocales < 0.18 or ratio_vocales > 0.78:
            return False, "Texto aleatorio (vocal/consonante)"

    if any(len(p) > 24 for p in palabras):
        return False, "Palabras sin espacios / corrupto"
    if RE_5_CONSONANTES.search(letras_totales):
        return False, "Secuencia aleatoria de consonantes"

    return True, None


def detectar_idioma_registro(fragmentos):
    frases = [f for f in fragmentos if len(f.split()) >= 2]
    texto_analisis = " ".join(frases) if frases else " ".join(fragmentos)
    solo_palabras = RE_SOLO_PALABRAS.sub("", texto_analisis).strip()

    if len(solo_palabras) < 4:
        return False, "Texto insuficiente para idioma", None

    texto_lower = solo_palabras.lower()
    if len(RE_FRANCES_CORTO.findall(texto_lower)) >= 2:
        return False, "Idioma no permitido (FR)", None
    if len(RE_ALEMAN_CORTO.findall(texto_lower)) >= 2:
        return False, "Idioma no permitido (DE)", None
    if len(RE_ITALIANO_CORTO.findall(texto_lower)) >= 2:
        return False, "Idioma no permitido (IT)", None
    if len(RE_PORTUGUES_CORTO.findall(texto_lower)) >= 2:
        return False, "Idioma no permitido (PT)", None

    confianzas = detector.compute_language_confidence_values(solo_palabras)
    if not confianzas:
        return False, "Idioma no detectable", None

    top = confianzas[0]
    idioma_top = top.language

    if idioma_top in IDIOMAS_PERMITIDOS:
        return True, None, IDIOMAS_PERMITIDOS[idioma_top][0]

    if len(solo_palabras) < 18 and top.value < 0.65:
        for cand in confianzas[1:4]:
            if cand.language in IDIOMAS_PERMITIDOS and (top.value - cand.value) < 0.25:
                return True, None, IDIOMAS_PERMITIDOS[cand.language][0]

    cod = CODIGOS_IDIOMA.get(idioma_top, idioma_top.name[:2])
    return False, f"Idioma no permitido ({cod})", None


def guardar_xml(raiz, ruta_archivo):
    arbol = ET.ElementTree(raiz)
    if hasattr(ET, "indent"):
        ET.indent(arbol, space="  ", level=0)
    arbol.write(ruta_archivo, encoding="utf-8", xml_declaration=True)


# ==============================================================================
# 3. DETECCIÓN DE ESTRUCTURA Y EXTRACCIÓN DE METADATOS
# ==============================================================================

def detectar_registros_automaticamente(root):
    todos_los_elementos = list(root.iter())[1:]
    contenedores = [el for el in todos_los_elementos if len(el) > 0]
    candidatos = contenedores if contenedores else todos_los_elementos
    if not candidatos:
        return [], "ninguna"
    conteo = Counter(el.tag for el in candidatos)
    etiqueta_ganadora, _ = conteo.most_common(1)[0]
    registros = [el for el in candidatos if el.tag == etiqueta_ganadora]
    return registros, limpiar_etiqueta(etiqueta_ganadora)


def parsear_fecha_str(val):
    match_fecha = RE_FECHA.search(val)
    if not match_fecha:
        return None, None
    f_str = match_fecha.group(1)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(f_str, fmt), f_str
        except ValueError:
            pass
    return None, None


def extraer_metadatos_it(elemento):
    datos = {
        "dia": "Desconocido",
        "franja": "Sin hora",
        "mes": "Desconocido",
        "anio": "Desconocido",
        "anio_num": None,
        "fecha_str": None,
        "departamento": None,
        "categoria": None,
        "prioridad": None,
        "estado": None,
        "canal": None,
        "tecnico": None,
        "sede": None,
        "sla": None,
    }

    dias_es = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses_es = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]

    reglas_etiquetas = {
        "departamento": ("depart", "dept", "area", "equipo", "team", "grupo", "cola", "unidad"),
        "categoria":    ("categ", "tipo", "type", "servicio", "clasificacion"),
        "prioridad":    ("prior", "urgen", "sever", "critic", "impact", "puntual", "continua"),
        "estado":       ("estado", "status", "situacion", "fase", "resolucion"),
        "canal":        ("canal", "origen", "fuente", "source"),
        "tecnico":      ("tecnic", "asignad", "agent", "responsable", "operador", "soporte"),
        "sede":         ("sede", "oficina", "centro", "ubicacion", "localizacion", "planta"),
        "sla":          ("sla", "plazo", "vencid", "cumplim"),
    }

    fecha_incidencia_dt = None
    fecha_incidencia_str = None
    fecha_fallback_dt = None
    fecha_fallback_str = None

    for hijo in elemento.iter():
        if hijo is elemento or es_campo_etiqueta(hijo.tag) or es_campo_nombre(hijo.tag):
            continue
        tag = limpiar_etiqueta(hijo.tag).lower()
        val = (hijo.text or "").strip()
        if not val:
            continue

        if len(val) <= 35 and len(val.split()) <= 4 and ":" not in val:
            for campo, palabras_clave in reglas_etiquetas.items():
                if datos[campo] is None and any(k in tag for k in palabras_clave):
                    datos[campo] = val

        if es_campo_dia_incidencia(hijo.tag):
            dt, f_str = parsear_fecha_str(val)
            if dt:
                fecha_incidencia_dt = dt
                fecha_incidencia_str = f_str
        elif fecha_fallback_dt is None:
            dt, f_str = parsear_fecha_str(val)
            if dt:
                fecha_fallback_dt = dt
                fecha_fallback_str = f_str

        match_hora = RE_HORA.search(val)
        if match_hora and datos["franja"] == "Sin hora":
            h = int(match_hora.group(1))
            m = int(match_hora.group(2))
            s = int(match_hora.group(3) or 0)
            if not (es_campo_dia_incidencia(hijo.tag) and h == 0 and m == 0 and s == 0):
                if 6 <= h < 14:
                    datos["franja"] = "Mañana (06:00 - 13:59)"
                elif 14 <= h < 21:
                    datos["franja"] = "Tarde (14:00 - 20:59)"
                else:
                    datos["franja"] = "Noche (21:00 - 05:59)"

    dt_final = fecha_incidencia_dt or fecha_fallback_dt
    f_final = fecha_incidencia_str or fecha_fallback_str
    if dt_final:
        datos["dia"] = dias_es[dt_final.weekday()]
        datos["mes"] = meses_es[dt_final.month - 1]
        datos["anio"] = str(dt_final.year)
        datos["anio_num"] = dt_final.year
        datos["fecha_str"] = f_final

    return datos


# ==============================================================================
# 4. GRÁFICAS EN TERMINAL
# ==============================================================================

def imprimir_grafico_barras(titulo, contador, orden_fijo=None, color="\033[96m", es_descarte=False):
    print(f"\n{color}>>> {titulo}{RESET_COLOR}")
    print(f"{color}{'-' * 86}{RESET_COLOR}")
    if not contador:
        print("  Sin datos disponibles.")
        return

    if orden_fijo:
        claves = [k for k in orden_fijo if k in contador]
        claves += [k for k in contador if k not in claves]
    else:
        claves = [k for k, _ in contador.most_common()]

    max_valor = max(contador.values())
    total = sum(contador.values())
    ancho_barra = 32

    for i, clave in enumerate(claves):
        cantidad = contador[clave]
        porcentaje = (cantidad / total) * 100
        largo = int((cantidad / max_valor) * ancho_barra) if max_valor > 0 else 0

        if "(Válido)" in clave:
            c_barra = "\033[92m"
        elif es_descarte or "descartados" in clave.lower() or "erróneo" in clave.lower():
            c_barra = "\033[91m"
        else:
            c_barra = COLORES[i % len(COLORES)]

        barra = f"{c_barra}{'█' * largo}{RESET_COLOR}"
        espacios = " " * (ancho_barra - largo)
        clave_mostrar = clave[:32] + ".." if len(clave) > 34 else clave
        print(f"  {clave_mostrar:<34} | {barra}{espacios} {cantidad:>4} ({porcentaje:5.1f}%)")


# ==============================================================================
# 5. GENERADOR DE PÁGINA WEB INTERACTIVA (FASE 1: AUDITORÍA + FASE 2: GRÁFICAS)
# ==============================================================================

def construir_registro_web(idx, item, es_valido, motivo_descarte, idioma_cod, meta):
    """Empaqueta cada incidencia en un diccionario limpio para la interfaz web."""
    campos = []
    nombre = ""
    equipo = ""
    descripcion_partes = []

    for hijo in item.iter():
        if hijo is item:
            continue
        tag = limpiar_etiqueta(hijo.tag)
        val = (hijo.text or "").strip()
        if not val:
            continue
        campos.append({"tag": tag, "val": val})
        if es_campo_nombre(hijo.tag) and not nombre:
            nombre = val
        elif es_campo_etiqueta(hijo.tag) and not equipo:
            equipo = val
        elif not es_campo_dia_incidencia(hijo.tag) and not RE_SOLO_NUM_FECHA.fullmatch(val):
            descripcion_partes.append(val)

    idiomas_mapa = {"es": "Español", "ca": "Catalán", "en": "Inglés"}
    idioma_txt = idiomas_mapa.get(idioma_cod, "No válido / N/A")

    return {
        "id": idx,
        "tag": limpiar_etiqueta(item.tag),
        "estado": "aceptada" if es_valido else "descartada",
        "estadoOriginal": "aceptada" if es_valido else "descartada",
        "motivo": "" if es_valido else (motivo_descarte or "Desconocido"),
        "motivoOriginal": "" if es_valido else (motivo_descarte or "Desconocido"),
        "idioma": idioma_txt,
        "nombre": nombre or "Sin nombre",
        "equipo": equipo or "Sin etiqueta",
        "fecha": meta.get("fecha_str") or "Sin fecha",
        "anio": meta.get("anio") or "Desconocido",
        "mes": meta.get("mes") or "Desconocido",
        "dia": meta.get("dia") or "Desconocido",
        "franja": meta.get("franja") or "Sin hora",
        "resumen": " | ".join(descripcion_partes)[:220] or "(Sin descripción)",
        "campos": campos,
    }


def generar_y_abrir_web(registros_web, root_tag, archivo_origen, ruta_html=ARCHIVO_WEB):
    """Genera el archivo HTML interactivo con logotipo corporativo y lo abre en el navegador."""
    datos_json = json.dumps(registros_web, ensure_ascii=False).replace("</", "<\\/")
    meta_json = json.dumps(
        {"rootTag": limpiar_etiqueta(root_tag), "archivoOrigen": archivo_origen},
        ensure_ascii=False,
    ).replace("</", "<\\/")

    favicon_svg = (
        "data:image/svg+xml,"
        "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 320 215'%3E"
        "%3Ccircle cx='105' cy='112' r='92' fill='%2300B2EE'/%3E"
        "%3Ccircle cx='105' cy='112' r='34' fill='%23ffffff'/%3E"
        "%3Cpath d='M164 42Q168 25 186 25L204 25L188 86L234 86L246 42Q250 25 268 25L286 25L245 178Q241 195 223 195L205 195L222 128L176 128L158 195L116 195Z' fill='%230076BE'/%3E"
        "%3C/svg%3E"
    )

    html = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Auditoría Manual de Incidencias IT</title>
  <link rel="icon" type="image/svg+xml" href="{favicon_svg}" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {{
      --bg: #0b1120;
      --panel: #111827;
      --card: #1e293b;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --green: #10b981;
      --green-bg: rgba(16, 185, 129, 0.14);
      --red: #ef4444;
      --red-bg: rgba(239, 68, 68, 0.14);
      --cyan: #06b6d4;
      --amber: #f59e0b;
      --indigo: #6366f1;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }}
    body {{ background: var(--bg); color: var(--text); min-height: 100vh; padding-bottom: 60px; }}
    header {{
      background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
      border-bottom: 1px solid var(--border);
      padding: 16px 28px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      position: sticky;
      top: 0;
      z-index: 50;
    }}
    .brand-wrap {{
      display: flex;
      align-items: center;
      gap: 16px;
    }}
    .logo-badge {{
      background: #ffffff;
      border-radius: 12px;
      padding: 6px 12px;
      display: flex;
      align-items: center;
      justify-content: center;
      box-shadow: 0 4px 14px rgba(0, 178, 238, 0.25);
      flex-shrink: 0;
    }}
    .logo-badge svg {{
      height: 40px;
      width: auto;
      display: block;
    }}
    .logo-badge-lg svg {{
      height: 52px;
      width: auto;
      display: block;
    }}
    .brand h1 {{ font-size: 1.35rem; font-weight: 700; letter-spacing: -0.3px; }}
    .brand p {{ color: var(--muted); font-size: 0.85rem; margin-top: 2px; }}
    .nav-tabs {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .btn {{
      border: 1px solid var(--border);
      background: var(--card);
      color: var(--text);
      padding: 9px 16px;
      border-radius: 10px;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.18s ease;
    }}
    .btn:hover {{ transform: translateY(-1px); border-color: var(--cyan); }}
    .btn-primary {{ background: linear-gradient(135deg, var(--indigo), var(--cyan)); border: none; color: #fff; }}
    .btn-green {{ background: var(--green-bg); border-color: var(--green); color: #34d399; }}
    .btn-green:hover {{ background: var(--green); color: #052e16; }}
    .btn-red {{ background: var(--red-bg); border-color: var(--red); color: #f87171; }}
    .btn-red:hover {{ background: var(--red); color: #fff; }}
    .btn-amber {{ background: rgba(245, 158, 11, 0.15); border-color: var(--amber); color: #fbbf24; }}
    .container {{ max-width: 1380px; margin: 24px auto; padding: 0 22px; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 22px;
    }}
    .kpi {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px 20px;
    }}
    .kpi-label {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.6px; }}
    .kpi-value {{ font-size: 2rem; font-weight: 800; margin-top: 6px; }}
    .kpi-sub {{ font-size: 0.82rem; color: var(--muted); margin-top: 4px; }}
    .toolbar {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px;
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      margin-bottom: 20px;
    }}
    .toolbar input, .toolbar select {{
      background: var(--card);
      border: 1px solid var(--border);
      color: var(--text);
      padding: 9px 12px;
      border-radius: 9px;
      font-size: 0.88rem;
      outline: none;
    }}
    .toolbar input {{ flex: 1; min-width: 240px; }}
    .toolbar input:focus, .toolbar select:focus {{ border-color: var(--cyan); }}
    .list {{ display: grid; gap: 14px; }}
    .inc-card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-left: 5px solid var(--green);
      border-radius: 14px;
      padding: 16px 20px;
      transition: border-color 0.2s;
    }}
    .inc-card.descartada {{ border-left-color: var(--red); }}
    .inc-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 10px;
    }}
    .badges {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .badge {{
      font-size: 0.76rem;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--card);
      border: 1px solid var(--border);
    }}
    .badge.ok {{ background: var(--green-bg); color: #34d399; border-color: var(--green); }}
    .badge.bad {{ background: var(--red-bg); color: #f87171; border-color: var(--red); }}
    .badge.mod {{ background: rgba(245, 158, 11, 0.16); color: #fbbf24; border-color: var(--amber); }}
    .inc-meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      font-size: 0.84rem;
      color: var(--muted);
      margin-bottom: 10px;
    }}
    .inc-meta strong {{ color: var(--text); }}
    .inc-desc {{
      background: rgba(15, 23, 42, 0.7);
      border: 1px solid #1e293b;
      border-radius: 10px;
      padding: 10px 14px;
      font-size: 0.9rem;
      line-height: 1.45;
      color: #e2e8f0;
      margin-bottom: 12px;
      word-break: break-word;
    }}
    details summary {{
      cursor: pointer;
      color: var(--cyan);
      font-size: 0.82rem;
      margin-bottom: 8px;
      user-select: none;
    }}
    .xml-fields {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 8px;
      margin-top: 8px;
    }}
    .xml-field {{
      background: var(--card);
      padding: 8px 10px;
      border-radius: 8px;
      font-size: 0.8rem;
    }}
    .xml-field span {{ color: var(--muted); display: block; font-size: 0.72rem; margin-bottom: 2px; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    .hidden {{ display: none !important; }}
    .charts-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(440px, 1fr));
      gap: 20px;
      margin-top: 18px;
    }}
    .chart-box {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px;
    }}
    .chart-box h3 {{ font-size: 1rem; margin-bottom: 14px; color: #e2e8f0; }}
    .chart-wrap {{ position: relative; height: 300px; }}
    .export-bar {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 20px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
      margin-bottom: 20px;
    }}
    .export-title {{
      display: flex;
      align-items: center;
      gap: 14px;
    }}
    .empty {{ text-align: center; padding: 50px; color: var(--muted); }}
    @media (max-width: 600px) {{
      .charts-grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand-wrap">
      <div class="logo-badge" title="Logotipo Corporativo">
        {LOGO_SVG}
      </div>
      <div class="brand">
        <h1>Auditoría Manual de Incidencias IT</h1>
        <p id="subtitulo">Cargando datos...</p>
      </div>
    </div>
    <div class="nav-tabs">
      <button class="btn" id="btnFase1" onclick="cambiarFase(1)">1. Revisión Manual</button>
      <button class="btn btn-primary" id="btnFase2" onclick="cambiarFase(2)">2. Finalizar y Ver Gráficas</button>
    </div>
  </header>

  <div class="container">
    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-label">Total Incidencias</div>
        <div class="kpi-value" id="kpiTotal">0</div>
        <div class="kpi-sub">Registros analizados</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Aceptadas (Válidas)</div>
        <div class="kpi-value" style="color: var(--green);" id="kpiOk">0</div>
        <div class="kpi-sub" id="kpiOkPct">0% del total</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Descartadas</div>
        <div class="kpi-value" style="color: var(--red);" id="kpiBad">0</div>
        <div class="kpi-sub" id="kpiBadPct">0% del total</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Cambios Manuales</div>
        <div class="kpi-value" style="color: var(--amber);" id="kpiMod">0</div>
        <div class="kpi-sub">Reclasificadas por ti</div>
      </div>
    </div>

    <!-- FASE 1: REVISIÓN MANUAL -->
    <section id="fase1">
      <div class="toolbar">
        <input type="text" id="buscador" placeholder="Buscar por nombre, equipo, descripción, motivo..." oninput="renderLista()" />
        <select id="filtroEstado" onchange="renderLista()">
          <option value="todas">Todos los estados</option>
          <option value="aceptada">Solo Aceptadas</option>
          <option value="descartada">Solo Descartadas</option>
          <option value="modificada">Solo Modificadas manualmente</option>
        </select>
        <select id="filtroMotivo" onchange="renderLista()">
          <option value="">Todos los motivos</option>
        </select>
        <select id="filtroIdioma" onchange="renderLista()">
          <option value="">Todos los idiomas</option>
          <option value="Español">Español</option>
          <option value="Catalán">Catalán</option>
          <option value="Inglés">Inglés</option>
          <option value="No válido / N/A">No válido / N/A</option>
        </select>
        <button class="btn btn-amber" onclick="deshacerTodo()">Restaurar todo</button>
      </div>
      <div id="listaIncidencias" class="list"></div>
    </section>

    <!-- FASE 2: GRÁFICAS Y EXPORTACIÓN -->
    <section id="fase2" class="hidden">
      <div class="export-bar">
        <div class="export-title">
          <div class="logo-badge logo-badge-lg">
            {LOGO_SVG}
          </div>
          <div>
            <strong>Informe Gráfico de Incidencias IT</strong>
            <div style="font-size: 0.83rem; color: var(--muted);">Las gráficas y los archivos reflejan todos tus cambios manuales al instante.</div>
          </div>
        </div>
        <div class="actions">
          <button class="btn btn-green" onclick="exportarXML('aceptada')">Descargar Aceptadas (.xml)</button>
          <button class="btn btn-red" onclick="exportarXML('descartada')">Descargar Descartadas (.xml)</button>
          <button class="btn" onclick="exportarCSV()">Descargar Resumen (.csv)</button>
        </div>
      </div>

      <div class="charts-grid">
        <div class="chart-box">
          <h3>Clasificación Global (Válidas vs Descartadas)</h3>
          <div class="chart-wrap"><canvas id="chartGlobal"></canvas></div>
        </div>
        <div class="chart-box">
          <h3>Motivos de Descarte</h3>
          <div class="chart-wrap"><canvas id="chartMotivos"></canvas></div>
        </div>
        <div class="chart-box">
          <h3>Incidencias Válidas por Idioma</h3>
          <div class="chart-wrap"><canvas id="chartIdiomas"></canvas></div>
        </div>
        <div class="chart-box">
          <h3>Incidencias Válidas por Mes</h3>
          <div class="chart-wrap"><canvas id="chartMes"></canvas></div>
        </div>
        <div class="chart-box">
          <h3>Incidencias Válidas por Día de la Semana</h3>
          <div class="chart-wrap"><canvas id="chartDia"></canvas></div>
        </div>
        <div class="chart-box">
          <h3>Incidencias Válidas por Franja Horaria</h3>
          <div class="chart-wrap"><canvas id="chartFranja"></canvas></div>
        </div>
      </div>
    </section>
  </div>

  <script>
    const META = {meta_json};
    let INCIDENCIAS = {datos_json};
    let charts = {{}};

    document.getElementById("subtitulo").textContent =
      `Archivo analizado: ${{META.archivoOrigen}} · Etiqueta raíz: <${{META.rootTag}}>`;

    function escapeHtml(str) {{
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    }}

    function escapeXml(str) {{
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&apos;");
    }}

    function actualizarKPIs() {{
      const total = INCIDENCIAS.length;
      const ok = INCIDENCIAS.filter(x => x.estado === "aceptada").length;
      const bad = total - ok;
      const mod = INCIDENCIAS.filter(x => x.estado !== x.estadoOriginal || x.motivo !== x.motivoOriginal).length;

      document.getElementById("kpiTotal").textContent = total;
      document.getElementById("kpiOk").textContent = ok;
      document.getElementById("kpiBad").textContent = bad;
      document.getElementById("kpiMod").textContent = mod;
      document.getElementById("kpiOkPct").textContent = total ? `${{((ok / total) * 100).toFixed(1)}}% del total` : "0%";
      document.getElementById("kpiBadPct").textContent = total ? `${{((bad / total) * 100).toFixed(1)}}% del total` : "0%";

      const sel = document.getElementById("filtroMotivo");
      const actual = sel.value;
      const motivos = [...new Set(INCIDENCIAS.map(x => x.motivo).filter(Boolean))].sort();
      sel.innerHTML = `<option value="">Todos los motivos</option>` +
        motivos.map(m => `<option value="${{escapeHtml(m)}}">${{escapeHtml(m)}}</option>`).join("");
      if (motivos.includes(actual)) sel.value = actual;
    }}

    function renderLista() {{
      actualizarKPIs();
      const q = document.getElementById("buscador").value.trim().toLowerCase();
      const fEstado = document.getElementById("filtroEstado").value;
      const fMotivo = document.getElementById("filtroMotivo").value;
      const fIdioma = document.getElementById("filtroIdioma").value;

      const filtradas = INCIDENCIAS.filter(inc => {{
        const esMod = inc.estado !== inc.estadoOriginal || inc.motivo !== inc.motivoOriginal;
        if (fEstado === "aceptada" && inc.estado !== "aceptada") return false;
        if (fEstado === "descartada" && inc.estado !== "descartada") return false;
        if (fEstado === "modificada" && !esMod) return false;
        if (fMotivo && inc.motivo !== fMotivo) return false;
        if (fIdioma && inc.idioma !== fIdioma) return false;
        if (q) {{
          const blob = `${{inc.nombre}} ${{inc.equipo}} ${{inc.resumen}} ${{inc.motivo}} ${{inc.fecha}}`.toLowerCase();
          if (!blob.includes(q)) return false;
        }}
        return true;
      }});

      const cont = document.getElementById("listaIncidencias");
      if (!filtradas.length) {{
        cont.innerHTML = `<div class="empty">No hay incidencias que coincidan con los filtros actuales.</div>`;
        return;
      }}

      cont.innerHTML = filtradas.map(inc => {{
        const esOk = inc.estado === "aceptada";
        const esMod = inc.estado !== inc.estadoOriginal || inc.motivo !== inc.motivoOriginal;
        return `
          <div class="inc-card ${{esOk ? "" : "descartada"}}">
            <div class="inc-head">
              <div class="badges">
                <span class="badge">#${{inc.id}}</span>
                <span class="badge ${{esOk ? "ok" : "bad"}}">${{esOk ? "✔ Aceptada" : "✘ Descartada"}}</span>
                ${{!esOk && inc.motivo ? `<span class="badge bad">${{escapeHtml(inc.motivo)}}</span>` : ""}}
                <span class="badge">${{escapeHtml(inc.idioma)}}</span>
                ${{esMod ? `<span class="badge mod">Editada manualmente</span>` : ""}}
              </div>
              <div class="actions">
                ${{esOk
                  ? `<button class="btn btn-red" onclick="descartar(${{inc.id}})">Descartar</button>`
                  : `<button class="btn btn-green" onclick="aceptar(${{inc.id}})">Aceptar</button>`
                }}
                ${{esMod ? `<button class="btn" onclick="restaurarUno(${{inc.id}})">Deshacer</button>` : ""}}
              </div>
            </div>
            <div class="inc-meta">
              <div><strong>Nombre:</strong> ${{escapeHtml(inc.nombre)}}</div>
              <div><strong>Equipo:</strong> ${{escapeHtml(inc.equipo)}}</div>
              <div><strong>Fecha:</strong> ${{escapeHtml(inc.fecha)}} (${{escapeHtml(inc.dia)}})</div>
              <div><strong>Franja:</strong> ${{escapeHtml(inc.franja)}}</div>
            </div>
            <div class="inc-desc">${{escapeHtml(inc.resumen)}}</div>
            <details>
              <summary>Ver todos los campos XML (${{inc.campos.length}})</summary>
              <div class="xml-fields">
                ${{inc.campos.map(c => `<div class="xml-field"><span>${{escapeHtml(c.tag)}}</span>${{escapeHtml(c.val)}}</div>`).join("")}}
              </div>
            </details>
          </div>
        `;
      }}).join("");
    }}

    function aceptar(id) {{
      const inc = INCIDENCIAS.find(x => x.id === id);
      if (!inc) return;
      inc.estado = "aceptada";
      inc.motivo = "";
      renderLista();
    }}

    function descartar(id) {{
      const inc = INCIDENCIAS.find(x => x.id === id);
      if (!inc) return;
      const motivo = prompt("Motivo del descarte manual:", inc.motivoOriginal || "Descarte manual");
      if (motivo === null) return;
      inc.estado = "descartada";
      inc.motivo = motivo.trim() || "Descarte manual";
      renderLista();
    }}

    function restaurarUno(id) {{
      const inc = INCIDENCIAS.find(x => x.id === id);
      if (!inc) return;
      inc.estado = inc.estadoOriginal;
      inc.motivo = inc.motivoOriginal;
      renderLista();
    }}

    function deshacerTodo() {{
      if (!confirm("¿Restaurar todas las incidencias a su estado automático original?")) return;
      INCIDENCIAS.forEach(inc => {{
        inc.estado = inc.estadoOriginal;
        inc.motivo = inc.motivoOriginal;
      }});
      renderLista();
    }}

    function cambiarFase(fase) {{
      document.getElementById("fase1").classList.toggle("hidden", fase !== 1);
      document.getElementById("fase2").classList.toggle("hidden", fase !== 2);
      if (fase === 2) renderGraficas();
    }}

    function contar(lista, campo, ordenFijo = null) {{
      const mapa = {{}};
      lista.forEach(item => {{
        const v = item[campo];
        if (!v || v === "Desconocido" || v === "Sin hora") return;
        mapa[v] = (mapa[v] || 0) + 1;
      }});
      let claves = Object.keys(mapa);
      if (ordenFijo) {{
        claves = ordenFijo.filter(k => mapa[k]).concat(claves.filter(k => !ordenFijo.includes(k)));
      }} else {{
        claves.sort((a, b) => mapa[b] - mapa[a]);
      }}
      return {{ labels: claves, values: claves.map(k => mapa[k]) }};
    }}

    function crearGrafica(canvasId, type, labels, data, colors, horizontal = false) {{
      if (charts[canvasId]) charts[canvasId].destroy();
      const ctx = document.getElementById(canvasId).getContext("2d");
      charts[canvasId] = new Chart(ctx, {{
        type,
        data: {{
          labels: labels.length ? labels : ["Sin datos"],
          datasets: [{{
            data: data.length ? data : [0],
            backgroundColor: colors,
            borderRadius: type === "bar" ? 8 : 0,
            borderWidth: 0
          }}]
        }},
        options: {{
          responsive: true,
          maintainAspectRatio: false,
          indexAxis: horizontal ? "y" : "x",
          plugins: {{
            legend: {{ display: type === "doughnut", labels: {{ color: "#e2e8f0" }} }}
          }},
          scales: type === "bar" ? {{
            x: {{ ticks: {{ color: "#94a3b8" }}, grid: {{ color: "rgba(148,163,184,0.12)" }} }},
            y: {{ ticks: {{ color: "#94a3b8" }}, grid: {{ color: "rgba(148,163,184,0.12)" }} }}
          }} : {{}}
        }}
      }});
    }}

    function renderGraficas() {{
      actualizarKPIs();
      const validas = INCIDENCIAS.filter(x => x.estado === "aceptada");
      const descartadas = INCIDENCIAS.filter(x => x.estado === "descartada");

      crearGrafica("chartGlobal", "doughnut", ["Aceptadas (Válidas)", "Descartadas"], [validas.length, descartadas.length], ["#10b981", "#ef4444"]);

      const cMotivos = contar(descartadas, "motivo");
      crearGrafica("chartMotivos", "bar", cMotivos.labels, cMotivos.values, "#ef4444", true);

      const cIdiomas = contar(validas, "idioma", ["Español", "Catalán", "Inglés"]);
      crearGrafica("chartIdiomas", "bar", cIdiomas.labels, cIdiomas.values, ["#10b981", "#06b6d4", "#6366f1"]);

      const meses = ["Enero","Febrero","Marzo","Abril","Mayo","Junio","Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"];
      const cMes = contar(validas, "mes", meses);
      crearGrafica("chartMes", "bar", cMes.labels, cMes.values, "#06b6d4");

      const dias = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"];
      const cDia = contar(validas, "dia", dias);
      crearGrafica("chartDia", "bar", cDia.labels, cDia.values, "#8b5cf6");

      const franjas = ["Mañana (06:00 - 13:59)", "Tarde (14:00 - 20:59)", "Noche (21:00 - 05:59)"];
      const cFranja = contar(validas, "franja", franjas);
      crearGrafica("chartFranja", "bar", cFranja.labels, cFranja.values, ["#f59e0b", "#06b6d4", "#6366f1"]);
    }}

    function descargarArchivo(contenido, nombre, mime) {{
      const blob = new Blob([contenido], {{ type: mime }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = nombre;
      a.click();
      URL.revokeObjectURL(url);
    }}

    function exportarXML(tipo) {{
      const lista = INCIDENCIAS.filter(x => x.estado === tipo);
      let xml = `<?xml version="1.0" encoding="UTF-8"?>\n<${{META.rootTag}}>\n`;
      lista.forEach(inc => {{
        const attr = tipo === "descartada" ? ` motivo_descarte="${{escapeXml(inc.motivo)}}"` : "";
        xml += `  <${{inc.tag}}${{attr}}>\n`;
        inc.campos.forEach(c => {{
          xml += `    <${{c.tag}}>${{escapeXml(c.val)}}</${{c.tag}}>\n`;
        }});
        xml += `  </${{inc.tag}}>\n`;
      }});
      xml += `</${{META.rootTag}}>\n`;
      const nombre = tipo === "aceptada" ? "incidencias_aceptadas_manual.xml" : "incidencias_descartadas_manual.xml";
      descargarArchivo(xml, nombre, "application/xml;charset=utf-8");
    }}

    function exportarCSV() {{
      const cab = ["ID", "Estado", "Motivo", "Idioma", "Nombre", "Equipo", "Fecha", "Mes", "Dia", "Franja", "Resumen"];
      const filas = INCIDENCIAS.map(i => [
        i.id, i.estado, i.motivo, i.idioma, i.nombre, i.equipo, i.fecha, i.mes, i.dia, i.franja, i.resumen
      ].map(v => `"${{String(v ?? "").replace(/"/g, '""')}}"`).join(","));
      descargarArchivo([cab.join(","), ...filas].join("\\n"), "resumen_incidencias.csv", "text/csv;charset=utf-8");
    }}

    renderLista();
  </script>
</body>
</html>
"""
    ruta = Path(ruta_html).resolve()
    ruta.write_text(html, encoding="utf-8")
    webbrowser.open(ruta.as_uri())
    return ruta


# ==============================================================================
# 6. PROCESAMIENTO PRINCIPAL
# ==============================================================================

def analizar_xml():
    inicio = time.perf_counter()
    imprimir_logo_ascii()

    try:
        tree = ET.parse(ARCHIVO_ENTRADA)
        root = tree.getroot()
    except FileNotFoundError:
        print(f"Error: No se encontró '{ARCHIVO_ENTRADA}'. Revisa el nombre o la ruta.")
        return
    except ET.ParseError as e:
        print(f"Error de formato en el archivo XML: {e}")
        return

    elementos, nombre_etiqueta = detectar_registros_automaticamente(root)
    if not elementos:
        print("No se pudieron detectar bloques de datos en este archivo XML.")
        return

    print(f"Estructura detectada: <{nombre_etiqueta}> ({len(elementos)} registros)")

    raiz_aceptadas = ET.Element(root.tag, root.attrib)
    raiz_descartadas = ET.Element(root.tag, root.attrib)

    total_buenos = 0
    total_descartados = 0
    stats_idiomas = Counter()
    stats_motivos_descarte = Counter()
    registros_web = []

    stats = {
        "dia": Counter(), "franja": Counter(), "mes": Counter(), "anio": Counter(),
        "departamento": Counter(), "categoria": Counter(), "prioridad": Counter(),
        "estado": Counter(), "canal": Counter(), "tecnico": Counter(),
        "sede": Counter(), "sla": Counter()
    }

    nombres_validos = {
        "es": "Español (Válido)",
        "ca": "Catalán (Válido)",
        "en": "Inglés (Válido)",
    }

    for idx, item in enumerate(tqdm(elementos, desc="Analizando incidencias", unit="reg", colour="green"), start=1):
        es_valido = True
        motivo_descarte = None
        idioma_detectado_final = None
        fragmentos_texto = []

        for hijo in item.iter():
            if hijo is item:
                continue
            val = (hijo.text or "").strip()

            if es_campo_etiqueta(hijo.tag):
                if val:
                    if RE_ATAQUE_BD.search(val):
                        es_valido = False
                        motivo_descarte = "Inyección BD / XSS"
                        break
                    if not es_etiqueta_valida(val):
                        es_valido = False
                        motivo_descarte = "Etiqueta equipo inválida"
                        break
                continue

            if es_campo_nombre(hijo.tag):
                ok_nom, motivo_nom = validar_nombre_completo(val)
                if not ok_nom:
                    es_valido = False
                    motivo_descarte = motivo_nom
                    break
                continue

            if not val:
                continue

            if RE_SOLO_NUM_FECHA.fullmatch(val) or RE_ID_TECNICO.fullmatch(val):
                continue

            ok_frag, motivo_frag = validar_fragmento(val)
            if not ok_frag:
                es_valido = False
                motivo_descarte = motivo_frag
                break

            fragmentos_texto.append(val)

        if es_valido and not fragmentos_texto:
            es_valido = False
            motivo_descarte = "Registro sin texto"

        meta = extraer_metadatos_it(item)

        if es_valido and meta["anio_num"] is not None and not (ANIO_MINIMO <= meta["anio_num"] <= ANIO_MAXIMO):
            es_valido = False
            motivo_descarte = f"Fecha fuera de rango ({meta['anio']})"

        if es_valido:
            ok_idioma, motivo_idioma, idioma_detectado_final = detectar_idioma_registro(fragmentos_texto)
            if not ok_idioma:
                es_valido = False
                motivo_descarte = motivo_idioma

        if es_valido:
            total_buenos += 1
            stats_idiomas[nombres_validos[idioma_detectado_final]] += 1
            raiz_aceptadas.append(copy.deepcopy(item))

            for clave, valor in meta.items():
                if clave in stats and valor and valor not in ("Desconocido", "Sin hora"):
                    stats[clave][valor] += 1
        else:
            total_descartados += 1
            stats_idiomas["Casos descartados"] += 1
            stats_motivos_descarte[motivo_descarte] += 1

            item_descartado = copy.deepcopy(item)
            item_descartado.set("motivo_descarte", motivo_descarte or "Desconocido")
            raiz_descartadas.append(item_descartado)

        registros_web.append(
            construir_registro_web(idx, item, es_valido, motivo_descarte, idioma_detectado_final, meta)
        )

    guardar_xml(raiz_aceptadas, ARCHIVO_ACEPTADAS)
    guardar_xml(raiz_descartadas, ARCHIVO_DESCARTADAS)

    tiempo_total = time.perf_counter() - inicio

    # --- MOSTRAR RESULTADOS EN BARRAS EN LA TERMINAL ---
    print("\n" + "=" * 86)
    imprimir_logo_ascii()
    print("=" * 86)
    print(f" INFORME DE INCIDENCIAS IT: '{ARCHIVO_ENTRADA}' | Etiqueta: <{nombre_etiqueta}>")
    print("=" * 86)

    imprimir_grafico_barras(
        "CLASIFICACIÓN DE REGISTROS (VÁLIDOS VS CASOS DESCARTADOS)",
        stats_idiomas,
        orden_fijo=["Español (Válido)", "Catalán (Válido)", "Inglés (Válido)", "Casos descartados"],
        color="\033[96m"
    )

    if stats_motivos_descarte:
        imprimir_grafico_barras(
            "CASOS DESCARTADOS POR MOTIVO (POR QUÉ SE HAN DESCARTADO)",
            stats_motivos_descarte,
            color="\033[91m",
            es_descarte=True
        )

    titulos = [
        ("departamento", "INCIDENCIAS VÁLIDAS POR DEPARTAMENTO / EQUIPO"),
        ("categoria",    "INCIDENCIAS VÁLIDAS POR CATEGORÍA / TIPO DE FALLO"),
        ("prioridad",    "INCIDENCIAS VÁLIDAS POR PRIORIDAD / URGENCIA"),
        ("estado",       "INCIDENCIAS VÁLIDAS POR ESTADO ACTUAL"),
        ("canal",        "INCIDENCIAS VÁLIDAS POR CANAL DE ENTRADA"),
        ("tecnico",      "TOP TÉCNICOS ASIGNADOS (CASOS VÁLIDOS)"),
        ("sede",         "INCIDENCIAS VÁLIDAS POR SEDE / UBICACIÓN"),
        ("sla",          "CUMPLIMIENTO DE SLA / PLAZOS (CASOS VÁLIDOS)"),
        ("anio",         "INCIDENCIAS VÁLIDAS POR AÑO DE INCIDENCIA (2024 - 2027)"),
        ("mes",          "INCIDENCIAS VÁLIDAS POR MES DE INCIDENCIA"),
        ("dia",          "INCIDENCIAS VÁLIDAS POR DÍA DE LA SEMANA DE INCIDENCIA"),
        ("franja",       "INCIDENCIAS VÁLIDAS POR FRANJA HORARIA DE ENVÍO (MAÑANA / TARDE / NOCHE)"),
    ]

    ordenes = {
        "dia": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
        "franja": ["Mañana (06:00 - 13:59)", "Tarde (14:00 - 20:59)", "Noche (21:00 - 05:59)"],
        "mes": [
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
        ],
    }

    for idx, (clave, titulo) in enumerate(titulos):
        if stats[clave]:
            color_seccion = COLORES[idx % len(COLORES)]
            imprimir_grafico_barras(
                titulo,
                stats[clave],
                orden_fijo=ordenes.get(clave),
                color=color_seccion
            )

    print("\n" + "=" * 86)
    print(f" RESUMEN GLOBAL: {total_buenos} Válidos | {total_descartados} Casos descartados | {len(elementos)} Total")
    print(" ARCHIVOS GENERADOS:")
    print(f"   \033[92m✔ Aceptadas  -> {ARCHIVO_ACEPTADAS} ({total_buenos} registros){RESET_COLOR}")
    print(f"   \033[91m✘ Descartadas -> {ARCHIVO_DESCARTADAS} ({total_descartados} registros){RESET_COLOR}")
    print(f" TIEMPO EMPLEADO: {tiempo_total:.2f} segundos")
    print("=" * 86 + "\n")

    # --- PREGUNTA AL FINAL DEL TODO ---
    if preguntar_modo_web():
        ruta_web = generar_y_abrir_web(registros_web, root.tag, ARCHIVO_ENTRADA, ARCHIVO_WEB)
        print(f"\n   \033[96m🌐 Web abierta -> {ruta_web}{RESET_COLOR}\n")
    else:
        print(f"\n   \033[93m🌐 Modo web    -> Omitido por el usuario{RESET_COLOR}\n")


if __name__ == "__main__":
    analizar_xml()