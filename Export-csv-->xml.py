import csv
import re
import unicodedata
import xml.etree.ElementTree as ET


def limpiar_nombre_etiqueta_xml(nombre, indice=0):
    """
    Convierte cualquier cabecera de CSV en un nombre de etiqueta XML válido:
    - Elimina tildes/diacríticos (ó -> o, ñ -> n, ç -> c)
    - Elimina caracteres inválidos como ':', '?', '¿', '!', '¡', '/', '(', ')', etc.
    - Reemplaza espacios y separadores por '_'
    - Garantiza que empiece por letra o '_' (nunca número, guion o punto)
    - Evita que empiece por 'xml' (reservado por el estándar XML)
    """
    if not nombre or not str(nombre).strip():
        return f"columna_{indice}"

    # 1. Quitar tildes y normalizar a ASCII
    texto = unicodedata.normalize("NFD", str(nombre).strip())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")

    # 2. Reemplazar espacios, guiones o barras por guion bajo
    texto = re.sub(r"[\s\-/]+", "_", texto)

    # 3. Eliminar cualquier carácter no permitido en nombres XML (como ':', '?', '¿', etc.)
    texto = re.sub(r"[^a-zA-Z0-9_.]", "", texto)

    # 4. Colapsar guiones bajos múltiples y quitar los de los extremos
    texto = re.sub(r"_+", "_", texto).strip("_.")

    # 5. Si quedó vacío, usar nombre genérico
    if not texto:
        return f"columna_{indice}"

    # 6. En XML una etiqueta no puede empezar por número ni punto
    if not re.match(r"^[a-zA-Z_]", texto):
        texto = f"campo_{texto}"

    # 7. En XML una etiqueta no puede empezar por 'xml' (en cualquier combinación de mayúsculas/minúsculas)
    if texto.lower().startswith("xml"):
        texto = f"campo_{texto}"

    return texto


def limpiar_texto_xml(valor):
    """Elimina caracteres de control ilegales en XML 1.0 y limpia espacios."""
    if valor is None:
        return ""
    texto = str(valor).strip()
    # Quitar caracteres de control no válidos en XML 1.0 (excepto \t, \n, \r)
    return re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", texto)


def csv_a_xml(archivo_csv, archivo_xml):
    raiz = ET.Element("datos")

    # utf-8-sig elimina automáticamente el BOM (\ufeff) si el CSV viene de Excel
    with open(archivo_csv, mode="r", encoding="utf-8-sig", newline="") as file:
        lector_csv = csv.DictReader(file)

        if not lector_csv.fieldnames:
            raise ValueError("El archivo CSV está vacío o no tiene cabeceras.")

        # Precalcular y asegurar nombres de etiqueta únicos y 100% válidos
        mapa_etiquetas = {}
        usadas = set()
        for idx, col in enumerate(lector_csv.fieldnames, start=1):
            base = limpiar_nombre_etiqueta_xml(col, idx)
            etiqueta = base
            contador = 2
            while etiqueta in usadas:
                etiqueta = f"{base}_{contador}"
                contador += 1
            usadas.add(etiqueta)
            mapa_etiquetas[col] = etiqueta

        for fila in lector_csv:
            # Saltar filas completamente vacías
            if not any(v and str(v).strip() for v in fila.values() if v is not None):
                continue

            item = ET.SubElement(raiz, "registro")

            for clave, valor in fila.items():
                if clave is None:
                    continue
                clave_limpia = mapa_etiquetas[clave]
                hijo = ET.SubElement(item, clave_limpia)
                hijo.text = limpiar_texto_xml(valor)

    arbol = ET.ElementTree(raiz)
    ET.indent(arbol, space="  ", level=0)
    arbol.write(archivo_xml, encoding="utf-8", xml_declaration=True)
    print(f"Archivo guardado exitosamente como '{archivo_xml}'")


if __name__ == "__main__":
    csv_a_xml("incidencies.csv", "incidencies.xml")