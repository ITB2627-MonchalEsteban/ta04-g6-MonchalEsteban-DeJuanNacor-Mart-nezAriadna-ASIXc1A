import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from langdetect import detect, DetectorFactory, LangDetectException
from tqdm import tqdm

DetectorFactory.seed = 0

# --- CONFIGURACIÓN ---
ARCHIVO_ENTRADA = "incidencies.xml"          # Cambia esto por el nombre de tu archivo XML
IDIOMAS_VALIDOS = {"es", "ca", "en"}   # es = Español, ca = Catalán, en = Inglés
ANIO_MINIMO = 2024
ANIO_MAXIMO = 2027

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


def limpiar_etiqueta(tag):
    """Elimina namespaces técnicos (ej. '{http://...}incidencia' -> 'incidencia')."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def obtener_textos_individuales(elemento):
    """
    Devuelve una lista con todos los bloques de texto relevantes del registro XML
    por separado, para validar cada uno sin que se mezclen idiomas.
    """
    textos = []
    for hijo in elemento.iter():
        val = (hijo.text or "").strip()
        if not val:
            continue
        # Ignorar fechas puras, horas puras o códigos numéricos/IDs (ej. "INC-1024", "2025-03-12")
        if re.fullmatch(r"[\d\-\/\:\.\s]+", val):
            continue
        if re.fullmatch(r"[A-Z]{1,5}-\d+", val, re.IGNORECASE):
            continue
        textos.append(val)
    return textos


def validar_legibilidad_fragmento(texto):
    """
    Valida un fragmento de texto individual.
    Filtra: alfabetos no latinos (armenio, silabario canadiense, cirílico, árabe...),
    francés, alemán, textos de 1 palabra como 'asd', aporreo de teclado y Lorem ipsum.
    """
    texto_limpio = texto.strip()
    if len(texto_limpio) < 4:
        return False, "Texto vacío o demasiado corto"

    # 0. Descartar CUALQUIER carácter que no sea latín básico/español/catalán, número o puntuación estándar
    # Esto bloquea al instante armenio, inuktitut (ᖃᓪᓗᓈᑎᑐᑦ), cirílico, árabe, chino, etc.
    letras_todas = [c for c in texto_limpio if c.isalpha()]
    letras_latinas = re.findall(r"[a-zA-ZáéíóúüñàèìòùçÁÉÍÓÚÜÑÀÈÌÒÙÇ]", texto_limpio)
    if not letras_todas or len(letras_latinas) < len(letras_todas):
        return False, "Alfabeto no permitido (no latino)"

    texto_lower = texto_limpio.lower()

    # 0.5 Detectar frases en francés o alemán
    palabras_frances = re.findall(
        r"\b(je|ne|pas|ce|qui|avec|dans|pour|sur|est|sont|mon|ma|mes|ordinateur|écran|problème|fonctionne|marche|devenu|bleu|et)\b",
        texto_lower
    )
    if len(palabras_frances) >= 2:
        return False, "Idioma no permitido (FR)"

    palabras_aleman = re.findall(
        r"\b(ich|habe|ein|eine|großes|nicht|und|das|ist|mein|computer|drucker|funktioniert|mit)\b",
        texto_lower
    )
    if len(palabras_aleman) >= 2 or "ß" in texto_lower:
        return False, "Idioma no permitido (DE)"

    # 1. Detectar textos de relleno clásicos y palabras sueltas de prueba (ej. "asd")
    patrones_basura = (
        "lorem ipsum", "dolor sit amet", "consectetur adipiscing",
        "tempor incididunt", "labore et dolore", "aliqua", "asdf",
        "qwert", "zxcv", "hjkl", "prueba", "test test", "xxx"
    )
    if texto_lower in ("asd", "qwe", "zxc", "aaa", "bbb", "test", "hola", "null", "none", "n/a"):
        return False, "Texto de relleno / prueba"
    if any(patron in texto_lower for patron in patrones_basura):
        return False, "Texto de relleno / Lorem ipsum"

    # 2. Detectar repetición excesiva de la misma letra seguida (ej. "aaaaaa")
    if re.search(r"(.)\1{3,}", texto_lower):
        return False, "Caracteres repetidos al azar"

    # 3. Comprobar proporción de vocales y consonantes en palabras
    palabras = re.findall(r"[a-záéíóúüñàèìòùç]{2,}", texto_lower)
    letras_totales = "".join(palabras)
    if len(letras_totales) >= 4:
        vocales = sum(1 for c in letras_totales if c in "aeiouáéíóúüàèìòù")
        ratio_vocales = vocales / len(letras_totales)
        if ratio_vocales < 0.20 or ratio_vocales > 0.75:
            return False, "Texto aleatorio (vocal/consonante)"

    # 4. Detectar palabras absurdamente largas sin espacios o 5+ consonantes seguidas
    if any(len(p) > 24 for p in palabras):
        return False, "Palabras sin espacios / corrupto"
    if re.search(r"[bcdfghjklmnñpqrstvwxyz]{5,}", letras_totales):
        return False, "Secuencia aleatoria de consonantes"

    return True, None


def detectar_registros_automaticamente(root):
    """Localiza automáticamente la etiqueta repetitiva que contiene cada registro."""
    todos_los_elementos = list(root.iter())[1:]
    contenedores = [el for el in todos_los_elementos if len(el) > 0]
    candidatos = contenedores if contenedores else todos_los_elementos

    if not candidatos:
        return [], "ninguna"

    conteo = Counter(el.tag for el in candidatos)
    etiqueta_ganadora, _ = conteo.most_common(1)[0]

    registros = [el for el in candidatos if el.tag == etiqueta_ganadora]
    return registros, limpiar_etiqueta(etiqueta_ganadora)


def extraer_metadatos_it(elemento):
    """Extrae automáticamente todas las dimensiones típicas de un XML de incidencias IT."""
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
        "prioridad":    ("prior", "urgen", "sever", "critic", "impact"),
        "estado":       ("estado", "status", "situacion", "fase", "resolucion"),
        "canal":        ("canal", "origen", "fuente", "source"),
        "tecnico":      ("tecnic", "asignad", "agent", "responsable", "operador", "soporte"),
        "sede":         ("sede", "oficina", "centro", "ubicacion", "localizacion", "planta"),
        "sla":          ("sla", "plazo", "vencid", "cumplim"),
    }

    for hijo in elemento.iter():
        tag = limpiar_etiqueta(hijo.tag).lower()
        val = (hijo.text or "").strip()
        if not val:
            continue

        # 1. Buscar coincidencias con las dimensiones IT (solo valores de etiqueta corta, nunca frases descriptivas)
        if len(val) <= 28 and len(val.split()) <= 3 and ":" not in val:
            for campo, palabras_clave in reglas_etiquetas.items():
                if datos[campo] is None and any(k in tag for k in palabras_clave):
                    datos[campo] = val

        # 2. Detectar fecha (YYYY-MM-DD o DD/MM/YYYY)
        match_fecha = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", val)
        if match_fecha and datos["dia"] == "Desconocido":
            f_str = match_fecha.group(1)
            for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
                try:
                    dt = datetime.strptime(f_str, fmt)
                    datos["dia"] = dias_es[dt.weekday()]
                    datos["mes"] = meses_es[dt.month - 1]
                    datos["anio"] = str(dt.year)
                    datos["anio_num"] = dt.year
                    datos["fecha_str"] = f_str
                    break
                except ValueError:
                    pass

        # 3. Detectar hora (HH:MM)
        match_hora = re.search(r"\b(\d{1,2}):\d{2}", val)
        if match_hora and datos["franja"] == "Sin hora":
            hora = int(match_hora.group(1))
            if 6 <= hora < 14:
                datos["franja"] = "Mañana (06:00 - 13:59)"
            elif 14 <= hora < 21:
                datos["franja"] = "Tarde (14:00 - 20:59)"
            else:
                datos["franja"] = "Noche (21:00 - 05:59)"

    return datos


def imprimir_grafico_barras(titulo, contador, orden_fijo=None, color="\033[96m", es_descarte=False):
    """Dibuja un gráfico de barras visual con colores en la terminal."""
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
            c_barra = "\033[92m"  # Verde para idiomas válidos
        elif es_descarte or "descartados" in clave.lower() or "erróneo" in clave.lower():
            c_barra = "\033[91m"  # Rojo para casos descartados y sus motivos
        else:
            c_barra = COLORES[i % len(COLORES)]

        barra = f"{c_barra}{'█' * largo}{RESET_COLOR}"
        espacios = " " * (ancho_barra - largo)
        print(f"  {clave:<34} | {barra}{espacios} {cantidad:>4} ({porcentaje:5.1f}%)")


def analizar_xml():
    inicio = time.perf_counter()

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

    print(f"\nEstructura detectada: <{nombre_etiqueta}> ({len(elementos)} registros)")

    total_buenos = 0
    total_descartados = 0
    stats_idiomas = Counter()
    stats_motivos_descarte = Counter()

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

    # Bucle ligero con barra de carga en terminal
    for item in tqdm(elementos, desc="Analizando incidencias", unit="reg", colour="green"):
        fragmentos = obtener_textos_individuales(item)
        meta = extraer_metadatos_it(item)

        es_valido = True
        motivo_descarte = None
        idioma_detectado_final = None

        if not fragmentos:
            es_valido = False
            motivo_descarte = "Registro sin texto"

        # 1. Validar CADA campo de texto del registro de forma independiente
        if es_valido:
            for frag in fragmentos:
                # Si es un valor corto de metadato conocido (ej. "Abierto", "Alta"), no exigir frase larga
                es_metadato_corto = len(frag.split()) == 1 and len(frag) > 3 and frag.lower() not in ("asd", "qwe", "zxc", "test", "null", "none")
                legible, motivo_leg = validar_legibilidad_fragmento(frag)
                if not legible:
                    es_valido = False
                    motivo_descarte = motivo_leg
                    break

                # Detectar idioma en fragmentos que sean frases (2 o más palabras)
                if not es_metadato_corto and len(frag.split()) >= 2:
                    try:
                        idiom = detect(frag).split("-")[0].strip().lower()
                        if idiom not in IDIOMAS_VALIDOS:
                            es_valido = False
                            motivo_descarte = f"Idioma no permitido ({idiom.upper()})"
                            break
                        # Guardar el idioma de la descripción más larga
                        if idioma_detectado_final is None or len(frag) > 15:
                            idioma_detectado_final = idiom
                    except LangDetectException:
                        es_valido = False
                        motivo_descarte = "Idioma no detectable"
                        break

        # Si ninguna frase tuvo 2+ palabras, intentar detectar sobre el texto unido
        if es_valido and idioma_detectado_final is None:
            texto_unido = " ".join(fragmentos)
            try:
                idiom = detect(texto_unido).split("-")[0].strip().lower()
                if idiom in IDIOMAS_VALIDOS:
                    idioma_detectado_final = idiom
                else:
                    es_valido = False
                    motivo_descarte = f"Idioma no permitido ({idiom.upper()})"
            except LangDetectException:
                es_valido = False
                motivo_descarte = "Idioma no detectable"

        # 2. Validar que la fecha (si existe) esté entre 2024 y 2027
        if es_valido and meta["anio_num"] is not None:
            if not (ANIO_MINIMO <= meta["anio_num"] <= ANIO_MAXIMO):
                es_valido = False
                motivo_descarte = f"Fecha fuera de rango ({meta['anio']})"

        # Clasificar resultado
        if es_valido:
            total_buenos += 1
            stats_idiomas[nombres_validos[idioma_detectado_final]] += 1

            for clave, valor in meta.items():
                if clave in stats and valor and valor not in ("Desconocido", "Sin hora"):
                    stats[clave][valor] += 1
        else:
            total_descartados += 1
            stats_idiomas["Casos descartados"] += 1
            stats_motivos_descarte[motivo_descarte] += 1

    tiempo_total = time.perf_counter() - inicio

    # --- MOSTRAR RESULTADOS EN BARRAS ---
    print("\n" + "=" * 86)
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
        ("anio",         "INCIDENCIAS VÁLIDAS POR AÑO (2024 - 2027)"),
        ("mes",          "INCIDENCIAS VÁLIDAS POR MES"),
        ("dia",          "INCIDENCIAS VÁLIDAS POR DÍA DE LA SEMANA"),
        ("franja",       "INCIDENCIAS VÁLIDAS POR FRANJA HORARIA (MAÑANA / TARDE / NOCHE)"),
    ]

    ordenes = {
        "dia": ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"],
        "franja": ["Mañana (06:00 - 13:59)", "Tarde (14:00 - 20:59)", "Noche (21:00 - 05:59)"],
        "mes": ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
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
    print(f" TIEMPO EMPLEADO: {tiempo_total:.2f} segundos")
    print("=" * 86 + "\n")


if __name__ == "__main__":
    analizar_xml()