import xml.etree.ElementTree as ET
from langdetect import detect, DetectorFactory, LangDetectException

# Fijar semilla para que la detección sea consistente entre ejecuciones
DetectorFactory.seed = 0

# --- CONFIGURACIÓN ---
ARCHIVO_ENTRADA = "incidencies.xml"          # Nombre de tu archivo XML
ETIQUETA_ITEM = "titulo_o_resumen_breve_de_la_incidencia_texto_corto_ejemplo_no_puedo_descargar_archivos"                 # Etiqueta principal de cada registro (ej. 'item', 'articulo', 'registro')
IDIOMAS_VALIDOS = {"es", "ca", "en"}   # es = Español, ca = Catalán, en = Inglés


def obtener_texto_elemento(elemento):
    """Extrae y concatena todo el texto contenido dentro de un elemento XML y sus hijos."""
    textos = [t.strip() for t in elemento.itertext() if t.strip()]
    return " ".join(textos)


def analizar_xml():
    try:
        tree = ET.parse(ARCHIVO_ENTRADA)
        root = tree.getroot()
    except FileNotFoundError:
        print(f"Error: No se encontró el archivo '{ARCHIVO_ENTRADA}'.")
        return
    except ET.ParseError as e:
        print(f"Error al leer el formato XML: {e}")
        return

    buenos = []
    erroneos = []

    # Analizar cada bloque del XML
    for indice, item in enumerate(root.findall(f".//{ETIQUETA_ITEM}"), start=1):
        texto = obtener_texto_elemento(item)

        if not texto or len(texto) < 3:
            idioma = "INDETERMINADO"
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

    # --- MOSTRAR RESULTADOS EN TERMINAL ---
    print("\n" + "=" * 60)
    print(f" RESULTADOS DEL ANÁLISIS DE '{ARCHIVO_ENTRADA}'")
    print("=" * 60)

    print(f"\n>>> REGISTROS BUENOS ({len(buenos)}) - [ES / CA / EN]:")
    print("-" * 60)
    if not buenos:
        print("No se encontraron registros válidos.")
    for r in buenos:
        print(f"#{r['indice']:02d} | Idioma: {r['idioma']:<4} | Texto: {r['texto']}")

    print(f"\n>>> REGISTROS ERRÓNEOS ({len(erroneos)}) - [Otros idiomas o vacíos]:")
    print("-" * 60)
    if not erroneos:
        print("No se encontraron registros erróneos.")
    for r in erroneos:
        print(f"#{r['indice']:02d} | Idioma: {r['idioma']:<4} | Texto: {r['texto']}")

    print("\n" + "=" * 60)
    print(f" RESUMEN: {len(buenos)} Buenos | {len(erroneos)} Erróneos | {len(buenos) + len(erroneos)} Total")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    analizar_xml()