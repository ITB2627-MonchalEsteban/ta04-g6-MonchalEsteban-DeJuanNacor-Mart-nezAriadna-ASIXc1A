import requests


def convertir_divisa(moneda_origen: str, moneda_destino: str, cantidad: float, api_key: str) -> None:
    par = f"{moneda_origen.upper()}_{moneda_destino.upper()}"
    url = f"https://api.api-ninjas.com/v1/exchangerate?pair={par}"
    headers = {"X-Api-Key": api_key}

    try:
        respuesta = requests.get(url, headers=headers, timeout=10)
        respuesta.raise_for_status()
        datos = respuesta.json()

        tasa = datos["exchange_rate"]
        resultado = cantidad * tasa

        print(f"Tasa actual ({par}): 1 {moneda_origen.upper()} = {tasa} {moneda_destino.upper()}")
        print(f"{cantidad:.2f} {moneda_origen.upper()} equivalen a {resultado:.2f} {moneda_destino.upper()}")

    except requests.exceptions.HTTPError as err:
        print(f"Error HTTP de la API: {err}")
        print(f"Detalle: {respuesta.text}")
    except requests.exceptions.RequestException as err:
        print(f"Error de conexión: {err}")
    except KeyError:
        print("No se encontró el par de divisas solicitado. Revisa los códigos ISO (ej. EUR, USD, MXN).")


if __name__ == "__main__":
    # Sustituye esto por tu API Key de api-ninjas.com
    MI_API_KEY = "K3iDHmHHyVCqUYM2Sk9ncDw2mcNl1lFmbxo8gOQa"

    origen = input("Moneda de origen (ej. EUR): ").strip()
    destino = input("Moneda de destino (ej. USD): ").strip()
    monto = float(input("Cantidad a convertir: "))

    convertir_divisa(origen, destino, monto, MI_API_KEY)