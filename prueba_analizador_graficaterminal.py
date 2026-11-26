import copy
import xml.etree.ElementTree as ET
import re
import sys
import unicodedata
from datetime import datetime
from collections import Counter
from lingua import Language, LanguageDetectorBuilder

# Asegura que la terminal de VS Code (incluso en Windows) soporte bloques Unicode y colores
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# --- CONFIGURACIÓN ---
ARCHIVO_XML = "incidencies.xml"
ARCHIVO_XML_LIMPIO = "incidencias_limpias.xml"
ETIQUETA_REGISTRO = "incidencia"
ETIQUETAS_EQUIPO = (
    "etiqueta_del_equipo_texto_corto_ejemplo_202500127",
    "cual_es_la_etiqueta_de_la_maquina_que_no_funciona",
)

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
    "ocio": "Juegos / Ocio (Solitario)",
    "nombre": "Nombre no válido (Alias)",
    "matematico": "Galimatías / Duplicados",
    "contexto": "Sin contexto informático",
    "idioma": "Otro idioma / Alfabeto"
}

ETIQUETAS_CORTAS_COLUMNA = {
    "bd": "SQL/XSS",
    "etiqueta": "Etiqueta",
    "codigo": "ASCII/Bin",
    "ocio": "Juegos",
    "nombre": "Nombre",
    "matematico": "Galimat.",
    "contexto": "Sin IT",
    "idioma": "Idioma"
}

DIAS_SEMANA_CORTOS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
DIAS_SEMANA_COMPLETOS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]

def normalizar(texto):
    texto = texto.lower().strip()
    return ''.join(
        c for c in unicodedata.normalize('NFD', texto)
        if unicodedata.category(c) != 'Mn'
    )

def parsear_fecha_incidencia(texto_fecha):
    """Intenta parsear fechas en formatos habituales de Google Forms."""
    limpio = texto_fecha.strip().split()[0]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(limpio, fmt)
        except ValueError:
            continue
    return None

def es_campo_etiqueta(tag):
    return tag in ETIQUETAS_EQUIPO or tag.startswith("cual_es_la_etiqueta_de_la_maquina_que_no_funciona")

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
# 4. SALIDA EN TERMINAL: PRIMERO ERRORES, DESPUÉS GRÁFICAS
# ==============================================================================

def barra_subcaracter(valor, maximo, ancho_max=34):
    if maximo <= 0 or valor <= 0:
        return ""
    proporcion = min(valor / maximo, 1.0)
    octavos_totales = int(round(proporcion * ancho_max * 8))
    bloques_enteros = octavos_totales // 8
    resto = octavos_totales % 8
    parciales = ["", "▏", "▎", "▍", "▌", "▋", "▊", "▉"]
    barra = "█" * bloques_enteros
    if resto > 0 and bloques_enteros < ancho_max:
        barra += parciales[resto]
    return barra

def dibujar_grafica_columnas(items, altura=10):
    """Dibuja una gráfica de columnas verticales con ejes X/Y en la terminal."""
    GRIS = "\033[90m"
    NEGRITA = "\033[1m"
    RESET = "\033[0m"

    if not items:
        return

    max_val = max(v for _, v, _ in items)
    if max_val <= 0:
        max_val = 1

    alturas_barras = []
    for _, val, _ in items:
        if val <= 0:
            alturas_barras.append(0)
        else:
            h = int(round((val / max_val) * altura))
            alturas_barras.append(max(1, h))

    ancho_col = 10  # Ancho de cada columna en caracteres

    for fila in range(altura + 1, 0, -1):
        if fila == altura:
            eje_y = f"{GRIS}{max_val:>5} ┤ {RESET}"
        elif fila == altura // 2:
            eje_y = f"{GRIS}{max_val // 2:>5} ┤ {RESET}"
        else:
            eje_y = f"{GRIS}{'':>5} │ {RESET}"

        linea_cols = ""
        for idx, (_, val, color) in enumerate(items):
            bh = alturas_barras[idx]
            if fila == bh + 1:
                linea_cols += f"{NEGRITA}{str(val):^{ancho_col}}{RESET}"
            elif fila <= bh:
                linea_cols += f"   {color}████{RESET}   "
            else:
                linea_cols += " " * ancho_col

        print(eje_y + linea_cols)

    print(f"{GRIS}{0:>5} ┼{'─' * (len(items) * ancho_col)}{RESET}")
    etiquetas_x = "".join(f"{lbl[:9]:^{ancho_col}}" for lbl, _, _ in items)
    print(f"{'':>7}{etiquetas_x}\n")

def mostrar_resultados_terminal(
    correctos,
    desglose,
    campos_error,
    longitudes_ok,
    longitudes_mal,
    errores_detalle,
    stats_mantenimiento
):
    total_malos = sum(desglose.values())
    total = correctos + total_malos

    if total == 0:
        print("No se encontraron registros para analizar.")
        return

    VERDE = "\033[92m"
    ROJO = "\033[91m"
    AMARILLO = "\033[93m"
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    AZUL = "\033[94m"
    BLANCO = "\033[97m"
    GRIS = "\033[90m"
    NEGRITA = "\033[1m"
    RESET = "\033[0m"

    ANCHO = 78

    # ==========================================================================
    # PASO 1: MOSTRAR PRIMERO TODAS LAS RESPUESTAS ERRÓNEAS DETECTADAS
    # ==========================================================================
    if errores_detalle:
        print(f"\n{NEGRITA}{ROJO}📋 LISTADO DE RESPUESTAS ERRÓNEAS DETECTADAS ({len(errores_detalle)}):{RESET}")
        print(f"{GRIS}{'═' * ANCHO}{RESET}")
        for err in errores_detalle:
            texto_una_linea = err["valor"].replace("\n", " ↵ ").replace("\r", "")
            if len(texto_una_linea) > 85:
                texto_una_linea = texto_una_linea[:82] + "..."

            print(
                f"{GRIS}#{err['num']:<4}{RESET} │ "
                f"{AMARILLO}{err['motivo']:<26}{RESET} │ "
                f"{CYAN}[{err['campo']}]{RESET}: "
                f"{ROJO}\"{texto_una_linea}\"{RESET}"
            )
        print(f"{GRIS}{'═' * ANCHO}{RESET}")
    else:
        print(f"\n{VERDE}✔ No se han detectado respuestas erróneas.{RESET}")

    # ==========================================================================
    # PASO 2: MOSTRAR LAS GRÁFICAS AL FINAL PARA QUE QUEDEN VISIBLES EN PANTALLA
    # ==========================================================================
    pct_ok = (correctos / total) * 100
    pct_mal = (total_malos / total) * 100

    motivos_ordenados = sorted(
        [(k, NOMBRES_CATEGORIAS[k], v) for k, v in desglose.items() if v > 0],
        key=lambda x: x[2],
        reverse=True
    )
    top_motivo = motivos_ordenados[0][1] if motivos_ordenados else "Ninguno"
    top_motivo_cant = motivos_ordenados[0][2] if motivos_ordenados else 0

    print("\n" + f"{GRIS}╔{'═' * (ANCHO - 2)}╗{RESET}")
    titulo = f"📊 RESUMEN Y GRÁFICAS DE AUDITORÍA  |  Archivo: {ARCHIVO_XML}"
    print(f"{GRIS}║{RESET} {NEGRITA}{BLANCO}{titulo:<{ANCHO - 5}}{RESET} {GRIS}║{RESET}")
    print(f"{GRIS}╚{'═' * (ANCHO - 2)}╝{RESET}")

    # Tarjetas KPI (4 columnas)
    w = 18
    print(f"{GRIS}┌{'─'*w}┐ ┌{'─'*w}┐ ┌{'─'*w}┐ ┌{'─'*w}┐{RESET}")
    print(
        f"{GRIS}│{RESET}{GRIS}{' TOTAL REGISTROS':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{GRIS}{' VÁLIDOS (OK)':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{GRIS}{' DESCARTADOS':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{GRIS}{' MAYOR FALLO':<{w}}{RESET}{GRIS}│{RESET}"
    )
    top_corto = top_motivo[:16]
    print(
        f"{GRIS}│{RESET} {NEGRITA}{BLANCO}{total:<{w-1}}{RESET}{GRIS}│ "
        f"│{RESET} {NEGRITA}{VERDE}{correctos:<{w-1}}{RESET}{GRIS}│ "
        f"│{RESET} {NEGRITA}{ROJO}{total_malos:<{w-1}}{RESET}{GRIS}│ "
        f"│{RESET} {NEGRITA}{AMARILLO}{top_corto:<{w-1}}{RESET}{GRIS}│{RESET}"
    )
    print(
        f"{GRIS}│{RESET}{GRIS}{' 100.0% del XML':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{VERDE}{f' {pct_ok:.1f}% aptos':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{ROJO}{f' {pct_mal:.1f}% basura':<{w}}{RESET}{GRIS}│ "
        f"│{RESET}{AMARILLO}{f' ({top_motivo_cant} casos)':<{w}}{RESET}{GRIS}│{RESET}"
    )
    print(f"{GRIS}└{'─'*w}┘ └{'─'*w}┘ └{'─'*w}┘ └{'─'*w}┘{RESET}\n")

    # GRÁFICA 1: Barra de porcentaje global
    print(f"{NEGRITA}{BLANCO}1. BARRA DE PORCENTAJE (VÁLIDOS VS. DESCARTADOS){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    ancho_pila = 64
    bloques_ok = int(round((correctos / total) * ancho_pila))
    bloques_mal = ancho_pila - bloques_ok
    barra_pila = f"{VERDE}{'█' * bloques_ok}{ROJO}{'█' * bloques_mal}{RESET}"
    print(f"  [{barra_pila}]")
    print(
        f"  {VERDE}✔ Válidos: {correctos} ({pct_ok:.1f}%){RESET}    "
        f"{ROJO}✘ Descartados: {total_malos} ({pct_mal:.1f}%){RESET}\n"
    )

    # GRÁFICA 2: Gráfica de columnas verticales (Válidos vs Top Motivos de Descarte)
    print(f"{NEGRITA}{BLANCO}2. GRÁFICA DE COLUMNAS (VÁLIDOS VS. PRINCIPALES ERRORES){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    columnas_g2 = [("Válidos", correctos, VERDE)]
    for clave, _, cant in motivos_ordenados[:6]:
        color_col = MAGENTA if clave == "bd" else ROJO
        columnas_g2.append((ETIQUETAS_CORTAS_COLUMNA[clave], cant, color_col))
    dibujar_grafica_columnas(columnas_g2, altura=9)

    # GRÁFICA 3: Desglose horizontal completo por motivo
    print(f"{NEGRITA}{BLANCO}3. DESGLOSE DETALLADO POR MOTIVO DE DESCARTE{RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    if motivos_ordenados:
        max_m = motivos_ordenados[0][2]
        for clave, nombre, cant in motivos_ordenados:
            pct_del_mal = (cant / total_malos) * 100
            color_b = MAGENTA if clave == "bd" else ROJO
            barra = barra_subcaracter(cant, max_m, ancho_max=34)
            print(f"  {BLANCO}{nombre:<26}{RESET} {GRIS}│{RESET}{color_b}{barra}{RESET} {NEGRITA}{cant}{RESET} {GRIS}({pct_del_mal:.1f}%){RESET}")
    else:
        print(f"  {VERDE}✔ Sin errores.{RESET}")
    print()

    # GRÁFICA 4: Casillas con más errores y longitud media
    print(f"{NEGRITA}{BLANCO}4. CASILLAS CON MÁS ERRORES Y LONGITUD MEDIA DE TEXTO{RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    top_campos = campos_error.most_common(5)
    if top_campos:
        max_c = top_campos[0][1]
        for campo, cant in top_campos:
            campo_corto = campo[:24] + ".." if len(campo) > 26 else campo
            barra = barra_subcaracter(cant, max_c, ancho_max=34)
            print(f"  {CYAN}{campo_corto:<26}{RESET} {GRIS}│{RESET}{CYAN}{barra}{RESET} {NEGRITA}{cant}{RESET}")
        print(f"  {GRIS}{'·' * (ANCHO - 4)}{RESET}")

    media_ok = sum(longitudes_ok) / len(longitudes_ok) if longitudes_ok else 0
    media_mal = sum(longitudes_mal) / len(longitudes_mal) if longitudes_mal else 0
    max_len = max(media_ok, media_mal, 1)

    print(f"  {BLANCO}{'Long. media (Válidos)':<26}{RESET} {GRIS}│{RESET}{VERDE}{barra_subcaracter(media_ok, max_len, 34)}{RESET} {NEGRITA}{media_ok:.1f} car.{RESET}")
    print(f"  {BLANCO}{'Long. media (Descartados)':<26}{RESET} {GRIS}│{RESET}{ROJO}{barra_subcaracter(media_mal, max_len, 34)}{RESET} {NEGRITA}{media_mal:.1f} car.{RESET}\n")

    # ==========================================================================
    # NUEVAS GRÁFICAS OPERATIVAS (SOLO SOBRE INCIDENCIAS VÁLIDAS)
    # ==========================================================================
    if correctos == 0:
        print(f"{AMARILLO}⚠ No hay registros válidos suficientes para generar estadísticas de soporte.{RESET}\n")
        return

    tipos_ok = stats_mantenimiento["tipos"]
    dias_semana_ok = stats_mantenimiento["dias_semana"]
    fechas_ok = stats_mantenimiento["fechas"]
    departamentos_ok = stats_mantenimiento["departamentos"]
    urgencia_ok = stats_mantenimiento["urgencia"]
    programas_ok = stats_mantenimiento["programas"]

    # GRÁFICA 5: Qué hay que arreglar más (Categorías y Programas afectados)
    print(f"{NEGRITA}{BLANCO}5. QUÉ HAY QUE ARREGLAR MÁS (PRIORIDAD SOBRE REGISTROS VÁLIDOS){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    top_tipos = tipos_ok.most_common()
    if top_tipos:
        max_t = top_tipos[0][1]
        for idx, (tipo, cant) in enumerate(top_tipos):
            pct_t = (cant / correctos) * 100
            nombre_corto = tipo.split("(")[0].strip()
            nombre_corto = nombre_corto[:24] + ".." if len(nombre_corto) > 26 else nombre_corto
            color_b = ROJO if idx == 0 else (AMARILLO if idx == 1 else CYAN)
            barra = barra_subcaracter(cant, max_t, ancho_max=34)
            print(f"  {BLANCO}{nombre_corto:<26}{RESET} {GRIS}│{RESET}{color_b}{barra}{RESET} {NEGRITA}{cant}{RESET} {GRIS}({pct_t:.1f}%){RESET}")

        foco_principal = top_tipos[0][0].split("(")[0].strip()
        print(f"  {AMARILLO}★ Foco principal a reparar: {NEGRITA}{foco_principal}{RESET} {AMARILLO}({top_tipos[0][1]} incidencias válidas){RESET}")

    top_progs = programas_ok.most_common(4)
    if top_progs:
        print(f"  {GRIS}{'·' * (ANCHO - 4)}{RESET}")
        max_p = top_progs[0][1]
        for prog, cant in top_progs:
            prog_corto = f"App: {prog}"
            prog_corto = prog_corto[:24] + ".." if len(prog_corto) > 26 else prog_corto
            barra = barra_subcaracter(cant, max_p, ancho_max=34)
            print(f"  {AZUL}{prog_corto:<26}{RESET} {GRIS}│{RESET}{AZUL}{barra}{RESET} {NEGRITA}{cant}{RESET}")
    print()

    # GRÁFICA 6: Qué día de la semana hay más problemas (Columnas verticales)
    print(f"{NEGRITA}{BLANCO}6. INCIDENCIAS POR DÍA DE LA SEMANA (QUÉ DÍA HAY MÁS PROBLEMAS){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    if dias_semana_ok:
        max_dia_val = max(dias_semana_ok.values())
        columnas_dias = []
        for idx_dia, dia_corto in enumerate(DIAS_SEMANA_CORTOS):
            cant = dias_semana_ok.get(idx_dia, 0)
            color_d = ROJO if (cant == max_dia_val and cant > 0) else CYAN
            columnas_dias.append((dia_corto, cant, color_d))
        dibujar_grafica_columnas(columnas_dias, altura=8)

        dia_pico_idx, dia_pico_cant = max(dias_semana_ok.items(), key=lambda x: x[1])
        pct_dia = (dia_pico_cant / sum(dias_semana_ok.values())) * 100
        print(
            f"  {ROJO}★ Día crítico de la semana: {NEGRITA}{DIAS_SEMANA_COMPLETOS[dia_pico_idx]}{RESET} "
            f"{ROJO}({dia_pico_cant} incidencias, {pct_dia:.1f}% del total con fecha){RESET}\n"
        )
    else:
        print(f"  {GRIS}No se encontraron fechas válidas en los registros.{RESET}\n")

    # GRÁFICA 7: Top fechas exactas con mayor volumen de incidencias
    print(f"{NEGRITA}{BLANCO}7. FECHAS EXACTAS CON MAYOR PICO DE AVERÍAS (TOP 5 DÍAS){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    top_fechas = fechas_ok.most_common(5)
    if top_fechas:
        max_f = top_fechas[0][1]
        for idx, (fecha_txt, cant) in enumerate(top_fechas):
            pct_f = (cant / correctos) * 100
            color_f = AMARILLO if idx == 0 else CYAN
            barra = barra_subcaracter(cant, max_f, ancho_max=34)
            print(f"  {BLANCO}{fecha_txt:<26}{RESET} {GRIS}│{RESET}{color_f}{barra}{RESET} {NEGRITA}{cant}{RESET} {GRIS}({pct_f:.1f}%){RESET}")
    else:
        print(f"  {GRIS}Sin datos de fecha disponibles.{RESET}")
    print()

    # GRÁFICA 8: Departamentos más afectados y Urgencia (Puntual vs Continua)
    print(f"{NEGRITA}{BLANCO}8. DEPARTAMENTOS MÁS AFECTADOS Y RECURRENCIA (PUNTUAL VS. CONTINUA){RESET}")
    print(f"{GRIS}{'─' * ANCHO}{RESET}")
    top_depts = departamentos_ok.most_common(5)
    if top_depts:
        max_dep = top_depts[0][1]
        for dept, cant in top_depts:
            pct_dep = (cant / correctos) * 100
            dept_corto = dept[:24] + ".." if len(dept) > 26 else dept
            barra = barra_subcaracter(cant, max_dep, ancho_max=34)
            print(f"  {CYAN}{dept_corto:<26}{RESET} {GRIS}│{RESET}{CYAN}{barra}{RESET} {NEGRITA}{cant}{RESET} {GRIS}({pct_dep:.1f}%){RESET}")

    top_urg = urgencia_ok.most_common()
    if top_urg:
        if top_depts:
            print(f"  {GRIS}{'·' * (ANCHO - 4)}{RESET}")
        max_u = top_urg[0][1]
        for urg, cant in top_urg:
            pct_u = (cant / correctos) * 100
            urg_corto = urg[:24] + ".." if len(urg) > 26 else urg
            color_u = ROJO if "continua" in urg.lower() else VERDE
            barra = barra_subcaracter(cant, max_u, ancho_max=34)
            print(f"  {BLANCO}{urg_corto:<26}{RESET} {GRIS}│{RESET}{color_u}{barra}{RESET} {NEGRITA}{cant}{RESET} {GRIS}({pct_u:.1f}%){RESET}")
    print()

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

    # Elemento raíz para el archivo XML limpio
    raiz_limpia = ET.Element(root.tag)

    total_registros = len(registros)
    correctos = 0
    desglose = {k: 0 for k in NOMBRES_CATEGORIAS.keys()}
    errores_detalle = []
    campos_error = Counter()
    longitudes_ok = []
    longitudes_mal = []

    stats_mantenimiento = {
        "tipos": Counter(),
        "dias_semana": Counter(),
        "fechas": Counter(),
        "departamentos": Counter(),
        "urgencia": Counter(),
        "programas": Counter()
    }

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

        # 1. Etiquetas de equipo y máquina de red (formato 202* + 5 dígitos, ej: 202500127)
        error_etiqueta = False
        for campo in registro.iter():
            if campo is registro or not es_campo_etiqueta(campo.tag):
                continue
            texto_etiqueta = campo.text if campo.text is not None else ""
            if texto_etiqueta and es_ataque_bd(texto_etiqueta):
                registrar_error("bd", campo.tag, texto_etiqueta.strip())
                error_etiqueta = True
                break
            if not es_etiqueta_valida(texto_etiqueta):
                registrar_error("etiqueta", campo.tag, texto_etiqueta.strip())
                error_etiqueta = True
                break

        if error_etiqueta:
            continue

        # 2. Revisión campo por campo
        fallo_detectado = False
        textos_descripcion = []
        valores_vistos = set()

        for campo in registro.iter():
            if campo is registro or es_campo_etiqueta(campo.tag):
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
        raiz_limpia.append(copy.deepcopy(registro))

        # Recopilar datos operativos solo de registros válidos
        fecha_incidencia_dt = None
        fecha_fallback_dt = None
        fecha_texto_encontrada = ""

        for campo in registro.iter():
            if campo is registro or not campo.text or not campo.text.strip():
                continue
            tag_l = campo.tag.lower()
            val = campo.text.strip()

            if "tipo_de_problema" in tag_l:
                stats_mantenimiento["tipos"][val] += 1
            elif "departamento" in tag_l or "area_de_trabajo" in tag_l:
                stats_mantenimiento["departamentos"][val] += 1
            elif "puntual" in tag_l or "continua" in tag_l:
                stats_mantenimiento["urgencia"][val] += 1
            elif "programa_afectado" in tag_l or "pograma_afectado" in tag_l:
                stats_mantenimiento["programas"][val] += 1
            elif "dia_de_incidencia" in tag_l or ("fecha" in tag_l and "marca" not in tag_l):
                dt = parsear_fecha_incidencia(val)
                if dt:
                    fecha_incidencia_dt = dt
                    fecha_texto_encontrada = dt.strftime("%Y-%m-%d")
            elif "marca_temporal" in tag_l or "timestamp" in tag_l:
                dt = parsear_fecha_incidencia(val)
                if dt and fecha_fallback_dt is None:
                    fecha_fallback_dt = dt
                    if not fecha_texto_encontrada:
                        fecha_texto_encontrada = dt.strftime("%Y-%m-%d")

        dt_final = fecha_incidencia_dt or fecha_fallback_dt
        if dt_final:
            stats_mantenimiento["dias_semana"][dt_final.weekday()] += 1
            stats_mantenimiento["fechas"][fecha_texto_encontrada] += 1

    print()
    mostrar_resultados_terminal(
        correctos,
        desglose,
        campos_error,
        longitudes_ok,
        longitudes_mal,
        errores_detalle,
        stats_mantenimiento
    )

    # Guardar todas las incidencias válidas en 'incidencias_limpias.xml'
    arbol_limpio = ET.ElementTree(raiz_limpia)
    if hasattr(ET, "indent"):
        ET.indent(arbol_limpio, space="  ", level=0)
    arbol_limpio.write(ARCHIVO_XML_LIMPIO, encoding="utf-8", xml_declaration=True)
    print(f"\033[92m💾 Archivo XML limpio generado: '{ARCHIVO_XML_LIMPIO}' ({correctos} incidencias válidas guardadas).\033[0m\n")


if __name__ == "__main__":
    analizar_xml()