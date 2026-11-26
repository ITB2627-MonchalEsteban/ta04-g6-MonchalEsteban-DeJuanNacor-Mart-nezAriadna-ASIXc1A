import xml.etree.ElementTree as ET
import re
import sys
import json
import os
import webbrowser
import unicodedata
from collections import Counter
from lingua import Language, LanguageDetectorBuilder

# --- CONFIGURACIÓN ---
ARCHIVO_XML = "incidencies.xml"
ETIQUETA_REGISTRO = "incidencia"
ETIQUETA_EQUIPO = "etiqueta_del_equipo_texto_corto_ejemplo_202500127"
ARCHIVO_HTML = "auditoria_incidencies.html"

# Si está en True, obliga a poner Nombre y Apellido (bloquea "Batman", "Admin", etc.)
EXIGIR_NOMBRE_Y_APELLIDO = True

IDIOMAS_PERMITIDOS = {Language.SPANISH, Language.CATALAN, Language.ENGLISH}

# ==============================================================================
# 1. LISTA BLANCA DE CONTEXTO INFORMÁTICO Y BLOQUEO DE JUEGOS/OCIO
# ==============================================================================

RAICES_INFORMATICA = (
    # Hardware y periféricos
    "ordenador", "ordinador", "pc", "equipo", "equip", "portatil", "laptop",
    "pantalla", "monitor", "teclado", "teclat", "raton", "ratoli", "mouse",
    "impresora", "escaner", "scanner", "cable", "cargador", "carregador",
    "bateria", "enchufe", "endoll", "altavoz", "altaveu", "audio", "sonido", "so",
    "microfono", "microfon", "camara", "webcam", "auricular", "disco", "disc",
    "usb", "pendrive", "memoria", "ram", "cpu", "torre", "placa", "fuente", "font",
    "servidor", "server", "router", "switch", "proyector", "projector",
    "pizarra", "pissarra", "movil", "mobil", "tablet", "telefono", "telefon",

    # Software, red y cuentas
    "internet", "wifi", "red", "xarxa", "network", "conexion", "connexio",
    "correo", "correu", "email", "mail", "cuenta", "compte", "account",
    "usuario", "usuari", "contrasena", "contrasenya", "password", "clave", "clau",
    "sesion", "sessio", "login", "acceso", "acces", "permiso", "permis",
    "windows", "linux", "mac", "office", "word", "excel", "powerpoint",
    "teams", "outlook", "chrome", "firefox", "edge", "navegador", "browser",
    "programa", "aplicacion", "aplicacio", "app", "software", "sistema",
    "archivo", "fitxer", "file", "carpeta", "folder", "pdf", "documento",
    "actualizar", "actualitzar", "update", "instalar", "instal", "licencia", "llicencia",
    "web", "pagina", "plataforma", "intranet", "moodle", "campus", "vpn",
    "antivirus", "virus", "driver", "controlador", "bios", "ip", "dns",

    # Síntomas, acciones y ubicaciones
    "error", "fallo", "falla", "averia", "avaria", "problema", "incidencia",
    "enciende", "encen", "arranca", "funciona", "carga", "carrega", "abre", "obre",
    "conecta", "connecta", "imprime", "imprimeix", "suena", "sona", "guarda", "desa",
    "lento", "lent", "bloqueado", "bloquejat", "colgado", "penjat", "congelado",
    "apagado", "apagat", "roto", "trencat", "suelto", "solt", "negra", "negre",
    "azul", "blau", "ruido", "soroll", "calienta", "escalfa", "parpadea",
    "arreglar", "revisar", "cambiar", "canviar", "configurar", "reiniciar",
    "aula", "despacho", "despatx", "oficina", "sala", "planta", "taller", "laboratorio"
)

RE_JUEGOS_OCIO = re.compile(
    r'\b(?:'
    r'solitario|solitari|solitaire|buscaminas|minesweeper|freecell|carta\s+blanca|'
    r'pinball|mahjong|tetris|pac-?man|minecraft|fortnite|roblox|valorant|'
    r'league\s+of\s+legends|counter\s+strike|csgo|cs2|brawl\s+stars|clash\s+royale|'
    r'candy\s+crush|among\s+us|steam|epic\s+games|riot\s+games|netflix|spotify|'
    r'tiktok|instagram|twitch|youtube|pornhub|onlyfans'
    r')\b',
    re.IGNORECASE
)

# ==============================================================================
# 2. REGLAS TÉCNICAS Y MATEMÁTICAS COMPILADAS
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
    Language.POLISH
).with_low_accuracy_mode().build()

RE_ETIQUETA_VALIDA = re.compile(r'^202\d{6}$')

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

RE_CAJAS = re.compile(r'[\u2500-\u259F]')
RE_SIMBOLOS_REP = re.compile(r'([_/\\|*#=~-]{4,})')
RE_NO_LETRAS = re.compile(r'[^a-zA-Z0-9áéíóúÁÉÍÓÚñÑüÜçÇ·\s.,;:¿?¡!()"-]')
RE_BINARIO = re.compile(r'(?:\b[01]{8}\b\s*){2,}|\b[01]{16,}\b')
RE_MORSE = re.compile(r'(?:^|\s)(?:[.-]{1,6}(?:\s+|/)){2,}[.-]{1,6}(?:\s|$)')

RE_CARACTERES_AJENOS = re.compile(
    r'[^\x00-\x7F'
    r'áéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·'
    r'¿¡€°ªº«»“”‘’—–…\s]'
)

RE_SOLO_PALABRAS = re.compile(r'[^a-zA-ZáéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·\s]')
VOCALES = set("aeiouáéíóúàèòïü")

NOMBRES_CATEGORIAS = {
    "bd": "Inyección BD / XSS",
    "etiqueta": "Etiqueta equipo inválida",
    "codigo": "ASCII / Binario / Morse",
    "ocio": "Juegos / Ocio (Solitario, etc.)",
    "nombre": "Nombre no válido (TEST/Alias)",
    "matematico": "Galimatías / Duplicados",
    "contexto": "Sin contexto informático",
    "idioma": "Otro idioma / Alfabeto raro"
}

def normalizar(texto):
    texto = texto.lower().strip()
    return ''.join(
        c for c in unicodedata.normalize('NFD', texto)
        if unicodedata.category(c) != 'Mn'
    )

# ==============================================================================
# 3. FUNCIONES DE VALIDACIÓN
# ==============================================================================

def es_etiqueta_valida(texto):
    if not texto or not texto.strip():
        return True
    return bool(RE_ETIQUETA_VALIDA.match(texto.strip()))

def es_ataque_bd(texto):
    return bool(RE_ATAQUE_BD.search(texto))

def es_juego_u_ocio(texto):
    return bool(RE_JUEGOS_OCIO.search(normalizar(texto)))

def es_codigo_o_ascii(texto):
    if texto.count('\n') >= 3:
        return True
    if RE_CAJAS.search(texto) or RE_SIMBOLOS_REP.search(texto):
        return True
    if RE_BINARIO.search(texto) or RE_MORSE.search(texto):
        return True
    limpio = texto.strip()
    if len(limpio) > 15:
        simbolos = len(RE_NO_LETRAS.findall(limpio))
        if (simbolos / len(limpio)) > 0.35:
            return True
    return False

def es_galimatias_matematico(texto):
    limpio = re.sub(r'\s+', '', texto.lower())
    if not limpio:
        return True

    if len(limpio) >= 8 and len(set(limpio)) <= 2:
        return True

    if any(len(palabra) > 22 for palabra in texto.split()):
        return True

    solo_letras = [c for c in limpio if c.isalpha()]
    if len(solo_letras) >= 5:
        num_vocales = sum(1 for c in solo_letras if c in VOCALES)
        ratio_vocales = num_vocales / len(solo_letras)
        if ratio_vocales < 0.18 or ratio_vocales > 0.78:
            return True

    return False

def es_nombre_humano_valido(texto_nombre):
    txt = texto_nombre.strip()
    if re.search(r'[^a-zA-ZáéíóúÁÉÍÓÚàèòÀÈÒïüÏÜñÑçÇ·\s\'-]', txt):
        return False

    palabras = [p for p in txt.split() if len(p) > 0]
    if EXIGIR_NOMBRE_Y_APELLIDO and len(palabras) < 2:
        return False

    palabras_largas = [
        p for p in palabras
        if p.lower() not in {"de", "del", "la", "las", "los", "el", "i", "y", "da", "dos"}
    ]
    if not palabras_largas:
        return False

    for p in palabras_largas:
        if len(p) < 2 or es_galimatias_matematico(p):
            return False

    return True

def tiene_contexto_informatico(texto_combinado):
    norm = normalizar(texto_combinado)
    palabras = re.findall(r'[a-z]+', norm)
    for palabra in palabras:
        if any(palabra.startswith(raiz) for raiz in RAICES_INFORMATICA):
            return True
    return False

def es_idioma_invalido(texto_combinado):
    if RE_CARACTERES_AJENOS.search(texto_combinado):
        return True

    solo_palabras = RE_SOLO_PALABRAS.sub('', texto_combinado).strip()
    if len(solo_palabras) < 20 or len(solo_palabras.split()) < 4:
        return False

    idioma = detector.detect_language_of(solo_palabras)
    if idioma is not None and idioma not in IDIOMAS_PERMITIDOS:
        return True

    return False

# ==============================================================================
# 4. TERMINAL (BARRA + LISTADO DE ERRORES) Y DASHBOARD HTML INTERACTIVO
# ==============================================================================

def mostrar_resultados_terminal(correctos, desglose, errores_detalle):
    total_malos = sum(desglose.values())
    total = correctos + total_malos
    
    if total == 0:
        print("No se encontraron registros para analizar.")
        return

    pct_ok = (correctos / total) * 100
    pct_mal = (total_malos / total) * 100

    ancho_barra = 42
    bloques_ok = int(round((correctos / total) * ancho_barra))
    bloques_mal = ancho_barra - bloques_ok

    VERDE = "\033[92m"
    ROJO = "\033[91m"
    AMARILLO = "\033[93m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    NEGRITA = "\033[1m"
    GRIS = "\033[90m"
    RESET = "\033[0m"

    barra = f"{VERDE}{'█' * bloques_ok}{ROJO}{'█' * bloques_mal}{RESET}"

    print("\n" + "=" * 72)
    print(f"{NEGRITA}📊 AUDITORÍA DE INCIDENCIAS DE INFORMÁTICA (Total: {total}){RESET}")
    print("=" * 72)
    print(f"[{barra}]")
    print(f"{VERDE}✔ Válidos para soporte : {correctos:<5} ({pct_ok:.1f}%){RESET}")
    print(f"{ROJO}✘ Descartados (basura) : {total_malos:<5} ({pct_mal:.1f}%){RESET}")
    print(f"{MAGENTA}   ├─ 🚨 Inyección BD / XSS           : {desglose['bd']}{RESET}")
    print(f"{AMARILLO}   ├─ 🏷️  Etiqueta equipo inválida     : {desglose['etiqueta']}{RESET}")
    print(f"{AMARILLO}   ├─ 🎮 Juegos / Ocio (Solitario...)  : {desglose['ocio']}{RESET}")
    print(f"{AMARILLO}   ├─ 🤖 ASCII / Binario / Morse       : {desglose['codigo']}{RESET}")
    print(f"{AMARILLO}   ├─ 👤 Nombre no válido (TEST/Alias) : {desglose['nombre']}{RESET}")
    print(f"{AMARILLO}   ├─ 🧮 Galimatías / Duplicados       : {desglose['matematico']}{RESET}")
    print(f"{AMARILLO}   ├─ 💻 Sin contexto informático      : {desglose['contexto']}{RESET}")
    print(f"{AMARILLO}   └─ 🌍 Otro idioma / Alfabeto raro   : {desglose['idioma']}{RESET}")
    print("=" * 72)

    if errores_detalle:
        print(f"\n{NEGRITA}{ROJO}📋 LISTADO DE RESPUESTAS ERRÓNEAS DETECTADAS ({len(errores_detalle)}):{RESET}")
        print("-" * 72)
        for err in errores_detalle:
            texto_una_linea = err["valor"].replace("\n", " ↵ ").replace("\r", "")
            if len(texto_una_linea) > 85:
                texto_una_linea = texto_una_linea[:82] + "..."
            
            print(
                f"{GRIS}#{err['num']:<4}{RESET} | "
                f"{AMARILLO}{err['motivo']:<28}{RESET} | "
                f"{CYAN}[{err['campo']}]{RESET}: "
                f"{ROJO}\"{texto_una_linea}\"{RESET}"
            )
        print("-" * 72 + "\n")

def generar_html_interactivo(correctos, desglose, campos_error, longitudes_ok, longitudes_mal, errores_detalle):
    total_malos = sum(desglose.values())
    total = correctos + total_malos
    if total == 0:
        return

    pct_ok = round((correctos / total) * 100, 1)
    pct_mal = round((total_malos / total) * 100, 1)

    # Preparamos los datos ordenados para las gráficas
    motivos_activos = sorted(
        [(NOMBRES_CATEGORIAS[k], v) for k, v in desglose.items() if v > 0],
        key=lambda x: x[1],
        reverse=True
    )
    motivo_principal = motivos_activos[0][0] if motivos_activos else "Ninguno"
    motivo_principal_cant = motivos_activos[0][1] if motivos_activos else 0

    top_campos = campos_error.most_common(7)
    media_ok = round(sum(longitudes_ok) / len(longitudes_ok), 1) if longitudes_ok else 0
    media_mal = round(sum(longitudes_mal) / len(longitudes_mal), 1) if longitudes_mal else 0

    # Serializamos los datos de forma segura (escapando '</' para que posibles ataques XSS del XML no rompan el HTML)
    datos_js = {
        "correctos": correctos,
        "totalMalos": total_malos,
        "motivosLabels": [x[0] for x in motivos_activos],
        "motivosData": [x[1] for x in motivos_activos],
        "camposLabels": [x[0] for x in top_campos],
        "camposData": [x[1] for x in top_campos],
        "mediaOk": media_ok,
        "mediaMal": media_mal,
        "errores": errores_detalle
    }
    json_seguro = json.dumps(datos_js, ensure_ascii=False).replace("</", "<\\/")

    html_contenido = f"""<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Auditoría de Incidencias IT</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {{
            --bg-main: #060608;
            --bg-card: #111116;
            --bg-card-hover: #17171f;
            --border-color: #24242e;
            --text-primary: #f4f4f6;
            --text-secondary: #9ca3af;
            --accent-green: #10b981;
            --accent-red: #f43f5e;
            --accent-amber: #f59e0b;
            --accent-cyan: #06b6d4;
            --accent-purple: #8b5cf6;
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }}

        body {{
            background-color: var(--bg-main);
            color: var(--text-primary);
            padding: 2rem;
            line-height: 1.5;
        }}

        .container {{
            max-width: 1400px;
            margin: 0 auto;
        }}

        header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 2rem;
            padding-bottom: 1.25rem;
            border-bottom: 1px solid var(--border-color);
            flex-wrap: wrap;
            gap: 1rem;
        }}

        header h1 {{
            font-size: 1.65rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            background: linear-gradient(90deg, #ffffff, #9ca3af);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}

        .badge-archivo {{
            background: #181820;
            border: 1px solid var(--border-color);
            padding: 0.45rem 0.9rem;
            border-radius: 999px;
            font-size: 0.85rem;
            color: var(--accent-cyan);
            font-family: monospace;
        }}

        /* KPIs */
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
            gap: 1.25rem;
            margin-bottom: 2rem;
        }}

        .kpi-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 14px;
            padding: 1.4rem;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }}

        .kpi-card:hover {{
            transform: translateY(-2px);
            border-color: #383848;
        }}

        .kpi-title {{
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-secondary);
            margin-bottom: 0.5rem;
        }}

        .kpi-value {{
            font-size: 2rem;
            font-weight: 700;
        }}

        .kpi-sub {{
            font-size: 0.85rem;
            margin-top: 0.35rem;
            color: var(--text-secondary);
        }}

        .text-green {{ color: var(--accent-green); }}
        .text-red {{ color: var(--accent-red); }}
        .text-amber {{ color: var(--accent-amber); }}

        /* Gráficas */
        .charts-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 1.5rem;
            margin-bottom: 2.5rem;
        }}

        @media (max-width: 950px) {{
            .charts-grid {{
                grid-template-columns: 1fr;
            }}
        }}

        .chart-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 14px;
            padding: 1.5rem;
            display: flex;
            flex-direction: column;
        }}

        .chart-card h2 {{
            font-size: 1.05rem;
            font-weight: 600;
            margin-bottom: 1.2rem;
            color: #e5e7eb;
        }}

        .chart-wrapper {{
            position: relative;
            height: 290px;
            width: 100%;
        }}

        /* Tabla de Errores */
        .table-section {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 14px;
            padding: 1.5rem;
        }}

        .table-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 1.25rem;
            flex-wrap: wrap;
            gap: 1rem;
        }}

        .table-header h2 {{
            font-size: 1.15rem;
            font-weight: 600;
        }}

        .controls {{
            display: flex;
            gap: 0.75rem;
            flex-wrap: wrap;
        }}

        input, select {{
            background: #09090d;
            border: 1px solid var(--border-color);
            color: var(--text-primary);
            padding: 0.55rem 0.9rem;
            border-radius: 8px;
            font-size: 0.9rem;
            outline: none;
        }}

        input:focus, select:focus {{
            border-color: var(--accent-cyan);
        }}

        .table-container {{
            overflow-x: auto;
            max-height: 500px;
            overflow-y: auto;
            border-radius: 8px;
            border: 1px solid var(--border-color);
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            text-align: left;
            font-size: 0.9rem;
        }}

        thead {{
            background: #181822;
            position: sticky;
            top: 0;
            z-index: 10;
        }}

        th {{
            padding: 0.85rem 1rem;
            color: var(--text-secondary);
            font-weight: 600;
            border-bottom: 1px solid var(--border-color);
        }}

        td {{
            padding: 0.8rem 1rem;
            border-bottom: 1px solid #1c1c24;
            vertical-align: top;
        }}

        tr:hover td {{
            background: #15151d;
        }}

        .tag-motivo {{
            display: inline-block;
            padding: 0.22rem 0.6rem;
            border-radius: 6px;
            font-size: 0.78rem;
            font-weight: 600;
            background: rgba(244, 63, 94, 0.14);
            color: #fb7185;
            border: 1px solid rgba(244, 63, 94, 0.3);
            white-space: nowrap;
        }}

        .tag-campo {{
            font-family: monospace;
            color: var(--accent-cyan);
            font-size: 0.83rem;
        }}

        .texto-error {{
            font-family: monospace;
            color: #d1d5db;
            white-space: pre-wrap;
            word-break: break-word;
            max-width: 600px;
        }}

        /* Scrollbar oscuro */
        ::-webkit-scrollbar {{ width: 8px; height: 8px; }}
        ::-webkit-scrollbar-track {{ background: #0a0a0e; }}
        ::-webkit-scrollbar-thumb {{ background: #2a2a36; border-radius: 4px; }}
        ::-webkit-scrollbar-thumb:hover {{ background: #3f3f50; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>📊 Auditoría de Incidencias Informáticas</h1>
                <p style="color: var(--text-secondary); font-size: 0.9rem; margin-top: 0.25rem;">
                    Control de calidad y filtrado automático de respuestas no válidas
                </p>
            </div>
            <div class="badge-archivo">Archivo: {ARCHIVO_XML}</div>
        </header>

        <!-- Tarjetas KPI -->
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-title">Total Analizados</div>
                <div class="kpi-value">{total}</div>
                <div class="kpi-sub">100% de registros en XML</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-title">Incidencias Válidas</div>
                <div class="kpi-value text-green">{correctos}</div>
                <div class="kpi-sub">{pct_ok}% aptas para soporte IT</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-title">Registros Descartados</div>
                <div class="kpi-value text-red">{total_malos}</div>
                <div class="kpi-sub">{pct_mal}% bromas, spam o errores</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-title">Principal Motivo de Fallo</div>
                <div class="kpi-value text-amber" style="font-size: 1.35rem; margin-top: 0.35rem;">{motivo_principal}</div>
                <div class="kpi-sub">{motivo_principal_cant} incidencias afectadas</div>
            </div>
        </div>

        <!-- 4 Gráficas Interactivas -->
        <div class="charts-grid">
            <div class="chart-card">
                <h2>1. Proporción Global (Válidos vs. Descartados)</h2>
                <div class="chart-wrapper">
                    <canvas id="chartDonut"></canvas>
                </div>
            </div>
            <div class="chart-card">
                <h2>2. Desglose por Motivo de Descarte</h2>
                <div class="chart-wrapper">
                    <canvas id="chartMotivos"></canvas>
                </div>
            </div>
            <div class="chart-card">
                <h2>3. Casillas del Formulario con Más Errores</h2>
                <div class="chart-wrapper">
                    <canvas id="chartCampos"></canvas>
                </div>
            </div>
            <div class="chart-card">
                <h2>4. Longitud Media del Texto (Caracteres)</h2>
                <div class="chart-wrapper">
                    <canvas id="chartLongitud"></canvas>
                </div>
            </div>
        </div>

        <!-- Tabla interactiva de registros erróneos -->
        <div class="table-section">
            <div class="table-header">
                <h2>🚨 Detalle de Respuestas Erróneas (<span id="contadorTabla">{len(errores_detalle)}</span>)</h2>
                <div class="controls">
                    <select id="filtroMotivo">
                        <option value="TODOS">Todos los motivos</option>
                    </select>
                    <input type="text" id="buscadorTexto" placeholder="Buscar texto o campo...">
                </div>
            </div>
            <div class="table-container">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 70px;"># Reg</th>
                            <th style="width: 230px;">Motivo de Descarte</th>
                            <th style="width: 220px;">Casilla / Campo</th>
                            <th>Contenido Detectado</th>
                        </tr>
                    </thead>
                    <tbody id="cuerpoTabla"></tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const DATOS = {json_seguro};

        // Configuración global oscura para Chart.js
        Chart.defaults.color = '#9ca3af';
        Chart.defaults.borderColor = '#22222c';
        Chart.defaults.font.family = "'Inter', sans-serif";

        // 1. Gráfica Donut
        new Chart(document.getElementById('chartDonut'), {{
            type: 'doughnut',
            data: {{
                labels: ['Válidos para soporte', 'Descartados (Basura)'],
                datasets: [{{
                    data: [DATOS.correctos, DATOS.totalMalos],
                    backgroundColor: ['#10b981', '#f43f5e'],
                    borderColor: '#111116',
                    borderWidth: 4,
                    hoverOffset: 8
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                cutout: '68%',
                plugins: {{
                    legend: {{ position: 'bottom', labels: {{ padding: 20, usePointStyle: true }} }}
                }}
            }}
        }});

        // 2. Gráfica Motivos (Barras Horizontales)
        new Chart(document.getElementById('chartMotivos'), {{
            type: 'bar',
            data: {{
                labels: DATOS.motivosLabels,
                datasets: [{{
                    label: 'Incidencias descartadas',
                    data: DATOS.motivosData,
                    backgroundColor: [
                        '#f43f5e', '#f59e0b', '#8b5cf6', '#06b6d4',
                        '#ec4899', '#eab308', '#6366f1', '#14b8a6'
                    ],
                    borderRadius: 6
                }}]
            }},
            options: {{
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{ legend: {{ display: false }} }},
                scales: {{
                    x: {{ beginAtZero: true, grid: {{ color: '#1c1c26' }} }},
                    y: {{ grid: {{ display: false }} }}
                }}
            }}
        }});

        // 3. Gráfica Campos con más errores
        new Chart(document.getElementById('chartCampos'), {{
            type: 'bar',
            data: {{
                labels: DATOS.camposLabels,
                datasets: [{{
                    label: 'Errores detectados',
                    data: DATOS.camposData,
                    backgroundColor: '#06b6d4',
                    borderRadius: 6,
                    maxBarThickness: 45
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{ legend: {{ display: false }} }},
                scales: {{
                    y: {{ beginAtZero: true, grid: {{ color: '#1c1c26' }} }},
                    x: {{ grid: {{ display: false }} }}
                }}
            }}
        }});

        // 4. Gráfica Longitud Media
        new Chart(document.getElementById('chartLongitud'), {{
            type: 'bar',
            data: {{
                labels: ['Incidencias Válidas', 'Incidencias Descartadas'],
                datasets: [{{
                    label: 'Promedio de caracteres',
                    data: [DATOS.mediaOk, DATOS.mediaMal],
                    backgroundColor: ['#10b981', '#f43f5e'],
                    borderRadius: 8,
                    maxBarThickness: 70
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                plugins: {{ legend: {{ display: false }} }},
                scales: {{
                    y: {{ beginAtZero: true, grid: {{ color: '#1c1c26' }} }},
                    x: {{ grid: {{ display: false }} }}
                }}
            }}
        }});

        // Lógica de filtrado de la tabla interactiva
        const selectMotivo = document.getElementById('filtroMotivo');
        const inputBuscar = document.getElementById('buscadorTexto');
        const tbody = document.getElementById('cuerpoTabla');
        const contadorTabla = document.getElementById('contadorTabla');

        // Rellenar el desplegable con los motivos únicos existentes
        const motivosUnicos = [...new Set(DATOS.errores.map(e => e.motivo))];
        motivosUnicos.forEach(m => {{
            const opt = document.createElement('option');
            opt.value = m;
            opt.textContent = m;
            selectMotivo.appendChild(opt);
        }});

        function escaparHTML(str) {{
            const div = document.createElement('div');
            div.textContent = str;
            return div.innerHTML;
        }}

        function renderizarTabla() {{
            const filtroM = selectMotivo.value;
            const textoB = inputBuscar.value.toLowerCase().trim();

            const filtrados = DATOS.errores.filter(item => {{
                const coincideMotivo = (filtroM === 'TODOS' || item.motivo === filtroM);
                const coincideTexto = !textoB ||
                    item.valor.toLowerCase().includes(textoB) ||
                    item.campo.toLowerCase().includes(textoB) ||
                    String(item.num).includes(textoB);
                return coincideMotivo && coincideTexto;
            }});

            contadorTabla.textContent = filtrados.length;

            if (filtrados.length === 0) {{
                tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:#6b7280; padding:2rem;">No hay registros que coincidan con el filtro.</td></tr>';
                return;
            }}

            tbody.innerHTML = filtrados.map(err => `
                <tr>
                    <td style="color:#6b7280; font-family:monospace;">#${{err.num}}</td>
                    <td><span class="tag-motivo">${{escaparHTML(err.motivo)}}</span></td>
                    <td class="tag-campo">${{escaparHTML(err.campo)}}</td>
                    <td class="texto-error">${{escaparHTML(err.valor)}}</td>
                </tr>
            `).join('');
        }}

        selectMotivo.addEventListener('change', renderizarTabla);
        inputBuscar.addEventListener('input', renderizarTabla);
        renderizarTabla();
    </script>
</body>
</html>"""

    with open(ARCHIVO_HTML, "w", encoding="utf-8") as f:
        f.write(html_contenido)

    ruta_absoluta = os.path.abspath(ARCHIVO_HTML)
    print(f"🌐 Dashboard HTML generado en: {ruta_absoluta}")
    webbrowser.open(f"file://{ruta_absoluta}")

# ==============================================================================
# 5. PROCESAMIENTO PRINCIPAL
# ==============================================================================

def analizar_xml():
    print("Cargando archivo XML...")
    try:
        tree = ET.parse(ARCHIVO_XML)
        root = tree.getroot()
    except FileNotFoundError:
        print(f"❌ Error: No se encuentra '{ARCHIVO_XML}'.")
        sys.exit(1)
    except ET.ParseError as e:
        print(f"❌ Error de sintaxis en el XML: {e}")
        sys.exit(1)

    registros = root.findall(f".//{ETIQUETA_REGISTRO}")
    if not registros:
        registros = list(root)

    total_registros = len(registros)
    correctos = 0
    desglose = {k: 0 for k in NOMBRES_CATEGORIAS.keys()}
    errores_detalle = []
    campos_error = Counter()
    longitudes_ok = []
    longitudes_mal = []

    for i, registro in enumerate(registros, start=1):
        if i % 100 == 0 or i == total_registros:
            print(f"\rProcesando: {i}/{total_registros} registros...", end="", flush=True)

        todos_los_textos = [c.text.strip() for c in registro.iter() if c is not registro and c.text and c.text.strip()]
        longitud_registro = sum(len(t) for t in todos_los_textos)

        def registrar_error(clave_motivo, nombre_campo, texto_culpable):
            desglose[clave_motivo] += 1
            campos_error[nombre_campo] += 1
            longitudes_mal.append(longitud_registro)
            errores_detalle.append({
                "num": i,
                "motivo": NOMBRES_CATEGORIAS[clave_motivo],
                "campo": nombre_campo,
                "valor": texto_culpable
            })

        # 1. Etiqueta del equipo
        campo_etiqueta = registro.find(f".//{ETIQUETA_EQUIPO}")
        texto_etiqueta = campo_etiqueta.text if campo_etiqueta is not None else ""
        
        if texto_etiqueta and es_ataque_bd(texto_etiqueta):
            registrar_error("bd", ETIQUETA_EQUIPO, texto_etiqueta.strip())
            continue
        if not es_etiqueta_valida(texto_etiqueta):
            registrar_error("etiqueta", ETIQUETA_EQUIPO, texto_etiqueta.strip())
            continue

        # 2. Revisión campo por campo
        fallo_detectado = False
        textos_descripcion = []
        valores_vistos = set()

        for campo in registro.iter():
            if campo is registro or campo.tag == ETIQUETA_EQUIPO:
                continue
            if not campo.text or not campo.text.strip():
                continue

            txt = campo.text.strip()
            tag_lower = campo.tag.lower()

            if es_ataque_bd(txt):
                registrar_error("bd", campo.tag, txt)
                fallo_detectado = True
                break
            if es_codigo_o_ascii(txt):
                registrar_error("codigo", campo.tag, txt)
                fallo_detectado = True
                break
            if es_juego_u_ocio(txt):
                registrar_error("ocio", campo.tag, txt)
                fallo_detectado = True
                break
            if RE_CARACTERES_AJENOS.search(txt):
                registrar_error("idioma", campo.tag, txt)
                fallo_detectado = True
                break

            txt_norm = normalizar(txt)
            if len(txt_norm) > 2 and txt_norm in valores_vistos:
                registrar_error("matematico", campo.tag, f"(Duplicado) {txt}")
                fallo_detectado = True
                break
            valores_vistos.add(txt_norm)

            if any(k in tag_lower for k in ("nombre", "nom", "name")):
                if not es_nombre_humano_valido(txt):
                    registrar_error("nombre", campo.tag, txt)
                    fallo_detectado = True
                    break
            else:
                if es_galimatias_matematico(txt):
                    registrar_error("matematico", campo.tag, txt)
                    fallo_detectado = True
                    break
                textos_descripcion.append(txt)

        if fallo_detectado:
            continue

        # 3. Revisión global de contexto informático e idioma
        texto_completo = " ".join(textos_descripcion)
        if not texto_completo.strip() or not tiene_contexto_informatico(texto_completo):
            registrar_error("contexto", "descripcion/global", texto_completo or "(Formulario vacío)")
            continue

        if es_idioma_invalido(texto_completo):
            registrar_error("idioma", "descripcion/global", texto_completo)
            continue

        correctos += 1
        longitudes_ok.append(longitud_registro)

    print()
    mostrar_resultados_terminal(correctos, desglose, errores_detalle)
    generar_html_interactivo(correctos, desglose, campos_error, longitudes_ok, longitudes_mal, errores_detalle)

if __name__ == "__main__":
    analizar_xml()