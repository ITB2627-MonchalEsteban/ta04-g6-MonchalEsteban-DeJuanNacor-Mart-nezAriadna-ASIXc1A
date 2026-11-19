import time
import xml.etree.ElementTree as ET
import re
from datetime import datetime
from collections import Counter
from langdetect import detect, DetectorFactory, LangDetectException
from tqdm import tqdm

DetectorFactory.seed = 0

# --- CONFIGURACIÓN ---
ARCHIVO_ENTRADA = "incidencies.xml"          # Nombre de tu archivo XML
IDIOMAS_VALIDOS = {"es", "ca", "en"}   # es = Español, ca = Catalán, en = Inglés


def limpiar_etiqueta(tag):
    """Elimina namespaces técnicos (ej. '{http://...}producto' -> 'producto')."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def obtener_texto_elemento(elemento):
    """Extrae y une todo el texto contenido dentro de un bloque y sus sub-etiquetas."""
    textos = [t.strip() for t in elemento.itertext() if t.strip()]
    return " ".join(textos)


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


def extraer_metadatos(elemento):
    """Busca automáticamente fechas/horas y categorías dentro de cada incidencia."""
    dia_semana = "Desconocido"
    franja = "Sin hora"
    mes = "Desconocido"
    categoria = "Sin categoría"

    dias_es = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses_es = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]

    for hijo in elemento.iter():
        tag = limpiar_etiqueta(hijo.tag).lower()
        val = (hijo.text or "").strip()
        if not val:
            continue

        # 1. Detectar categoría por nombre de etiqueta habitual
        if any(k in tag for k in ("categ", "tipo", "type", "grupo", "area", "dept", "seccion", "estado")):
            if categoria == "Sin categoría":
                categoria = val[:30]

        # 2. Detectar fecha (YYYY-MM-DD o DD/MM/YYYY) y hora (HH:MM)
        match_fecha = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", val)
        if match_fecha and dia_semana == "Desconocido":
            f_str = match_fecha.group(1)
            for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
                try:
                    dt = datetime.strptime(f_str, fmt)
                    dia_semana = dias_es[dt.weekday()]
                    mes = meses_es[dt.month - 1]
                    break
                except ValueError:
                    pass

        match_hora = re.search(r"\b(\d{1,2}):\d{2}", val)
        if match_hora and franja == "Sin hora":
            hora = int(match_hora.group(1))
            if 6 <= hora < 14:
                franja = "Mañana (06:00 - 13:59)"
            elif 14 <= hora < 21:
                franja = "Tarde (14:00 - 20:59)"
            else:
                franja = "Noche (21:00 - 05:59)"

    return dia_semana, franja, mes, categoria


def imprimir_grafico_barras(titulo, contador, orden_fijo=None):
    """Dibuja un gráfico de barras visual en la terminal."""
    print(f"\n>>> {titulo}")
    print("-" * 75)
    if not contador:
        print("  Sin datos disponibles.")
        return

    claves = [k for k in orden_fijo if k in contador] if orden_fijo else [k for k, _ in contador.most_common()]
    # Añadir claves restantes (ej. 'Desconocido') si existieran
    if orden_fijo:
        claves += [k for k in contador if k not in claves]

    max_valor = max(contador.values())
    total = sum(contador.values())
    ancho_barra = 32

    for clave in claves:
        cantidad = contador[clave]
        porcentaje = (cantidad / total) * 100
        largo = int((cantidad / max_valor) * ancho_barra) if max_valor > 0 else 0
        barra = "█" * largo
        print(f"  {clave:<24} | {barra:<32} {cantidad:>4} ({porcentaje:5.1f}%)")

def analizar_xml(stats_dias = Counter(), stats_franja = Counter(), stats_meses = Counter(), stats_categorias = Counter()):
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

    buenos = []
    erroneos = []

    # Bucle normal con barra de carga en terminal
    for indice, item in enumerate(tqdm(elementos, desc="Analizando XML", unit="reg", colour="green"), start=1):
        texto = obtener_texto_elemento(item)
        dia, franja, mes, categoria = extraer_metadatos(item)
        stats_dias[dia] += 1
        stats_franja[franja] += 1
        stats_meses[mes] += 1
        stats_categorias[categoria] += 1

        if not texto or len(texto) < 3:
            idioma = "VACÍO"
            es_valido = False
        else:
            try:
                idioma = detect(texto).upper()
                es_valido = idioma.lower() in IDIOMAS_VALIDOS
            except LangDetectException:
                idioma = "NO DETECTADO"
                es_valido = False

        registro = {
            "indice": indice,
            "idioma": idioma,
            "texto": texto
        }

        if es_valido:
            buenos.append(registro)
        else:
            erroneos.append(registro)

    tiempo_total = time.perf_counter() - inicio

    # --- MOSTRAR ESTADÍSTICAS EN BARRAS ---
    print("\n" + "=" * 75)
    print(f" ESTADÍSTICAS DE INCIDENCIAS ('{ARCHIVO_ENTRADA}')")
    print("=" * 75)

    imprimir_grafico_barras(
        "CLASIFICACIÓN POR IDIOMA (BUENOS VS ERRÓNEOS)",
        Counter({"Buenos (ES/CA/EN)": len(buenos), "Erróneos (Otros/Vacíos)": len(erroneos)})
    )
    imprimir_grafico_barras(
        "INCIDENCIAS POR DÍA DE LA SEMANA",
        stats_dias,
        orden_fijo=["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    )
    imprimir_grafico_barras(
        "INCIDENCIAS POR FRANJA HORARIA (MAÑANA / TARDE)",
        stats_franja,
        orden_fijo=["Mañana (06:00 - 13:59)", "Tarde (14:00 - 20:59)", "Noche (21:00 - 05:59)"]
    )
    imprimir_grafico_barras(
        "INCIDENCIAS POR MES",
        stats_meses,
        orden_fijo=["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
    )
    imprimir_grafico_barras(
        "INCIDENCIAS POR CATEGORÍA",
        stats_categorias
    )

    print("\n" + "=" * 75)
    print(f" RESUMEN: {len(buenos)} Buenos | {len(erroneos)} Erróneos | {len(elementos)} Total")
    print(f" TIEMPO EMPLEADO: {tiempo_total:.2f} segundos")
    print("=" * 75 + "\n")


if __name__ == "__main__":
    analizar_xml()