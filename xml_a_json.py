import json
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

# Asegura soporte de caracteres UTF-8 y colores en Windows / VS Code
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# --- CONFIGURACIÓN POR DEFECTO ---
# Prioriza el archivo revisado manualmente en la web si existe; si no, usa el del analizador
ARCHIVO_MANUAL = Path("incidencies_aceptadas_manual.xml")
ARCHIVO_AUTO = Path("incidencies_aceptadas.xml")

if len(sys.argv) > 1:
    ARCHIVO_XML_ENTRADA = Path(sys.argv[1])
elif ARCHIVO_MANUAL.exists():
    ARCHIVO_XML_ENTRADA = ARCHIVO_MANUAL
else:
    ARCHIVO_XML_ENTRADA = ARCHIVO_AUTO

ARCHIVO_JSON_SALIDA = (
    Path(sys.argv[2])
    if len(sys.argv) > 2
    else ARCHIVO_XML_ENTRADA.with_suffix(".json")
)

VERDE = "\033[92m"
CIAN = "\033[96m"
AMARILLO = "\033[93m"
ROJO = "\033[91m"
RESET = "\033[0m"


def limpiar_etiqueta(tag: str) -> str:
    """Elimina namespaces XML técnicos si existen."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def elemento_a_diccionario(elemento: ET.Element):
    """
    Convierte recursivamente un elemento XML (atributos, hijos y texto)
    en una estructura nativa de Python serializable a JSON.
    """
    hijos = list(elemento)
    texto = (elemento.text or "").strip()

    # Nodo hoja (sin etiquetas hijas)
    if not hijos:
        if elemento.attrib:
            datos = {f"@{k}": v for k, v in elemento.attrib.items()}
            datos["valor"] = texto if texto else None
            return datos
        return texto if texto else None

    # Nodo contenedor (con etiquetas hijas)
    resultado = {}
    if elemento.attrib:
        for k, v in elemento.attrib.items():
            resultado[f"@{k}"] = v

    for hijo in hijos:
        clave = limpiar_etiqueta(hijo.tag)
        valor_hijo = elemento_a_diccionario(hijo)

        if clave in resultado:
            # Si una misma etiqueta se repite dentro del mismo registro, agrupar en lista
            if not isinstance(resultado[clave], list):
                resultado[clave] = [resultado[clave]]
            resultado[clave].append(valor_hijo)
        else:
            resultado[clave] = valor_hijo

    if texto:
        resultado["#texto"] = texto

    return resultado


def convertir_xml_a_json(ruta_xml: Path = ARCHIVO_XML_ENTRADA, ruta_json: Path = ARCHIVO_JSON_SALIDA):
    """Lee el XML de incidencies aceptadas y lo traduce a un archivo JSON estructurado."""
    if not ruta_xml.exists():
        print(f"{ROJO}Error: No se encontró el archivo '{ruta_xml}'.{RESET}")
        print(
            f"{AMARILLO}Ejecuta primero 'ANALIZADOR_DEFINITIVO.py' o indica la ruta: "
            f"python xml_a_json.py ruta/archivo.xml{RESET}"
        )
        return

    try:
        tree = ET.parse(ruta_xml)
        root = tree.getroot()
    except ET.ParseError as e:
        print(f"{ROJO}Error de sintaxis en el XML '{ruta_xml}': {e}{RESET}")
        return

    registros_xml = list(root)
    incidencies_json = []

    for idx, item in enumerate(registros_xml, start=1):
        registro = elemento_a_diccionario(item)
        if not isinstance(registro, dict):
            registro = {"valor": registro}

        # Asegura un índice correlativo limpio sin pisar los campos originales del XML
        registro_ordenado = {"indice": idx, **registro}
        incidencies_json.append(registro_ordenado)

    estructura_final = {
        "metadata": {
            "archivo_origen": ruta_xml.name,
            "etiqueta_raiz": limpiar_etiqueta(root.tag),
            "fecha_exportacion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_aceptadas": len(incidencies_json),
        },
        "incidencies": incidencies_json,
    }

    with open(ruta_json, "w", encoding="utf-8") as f:
        json.dump(estructura_final, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 72)
    print(f"{CIAN} CONVERSIÓN XML -> JSON COMPLETADA{RESET}")
    print("=" * 72)
    print(f"  Archivo origen : {ruta_xml}")
    print(f"  Archivo JSON   : {VERDE}{ruta_json}{RESET}")
    print(f"  Registros      : {VERDE}{len(incidencies_json)} incidencies aceptadas{RESET}")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    convertir_xml_a_json()
