from collections import Counter
from datetime import date, datetime, timedelta
import requests

API_KEY = "UOoQWdVi5PK5WMm2n9w3gbBtSQ6TvKDBs4YzgwvB"  # <-- Pega aquí tu clave real de API Ninjas
URL_PARTIDOS = "https://api.api-ninjas.com/v1/soccermatches"
LIGA = "laliga"

DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]

# --- PALETA DE COLORES OFICIAL LALIGA (ANSI TrueColor 24-bit) ---
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

BG_LALIGA = "\033[48;2;255;75;68m"     # Rojo Coral LaLiga (#FF4B44)
BG_DARK = "\033[48;2;28;28;32m"       # Gris Antracita oscuro
C_CORAL = "\033[38;2;255;75;68m"      # Texto Rojo Coral LaLiga
C_BLANCO = "\033[38;2;255;255;255m"   # Blanco puro
C_ORO = "\033[38;2;255;209;102m"      # Dorado (Próximos)
C_VERDE = "\033[38;2;6;214;160m"      # Verde césped (Finalizados / Goles)
C_ROJO_VIVO = "\033[38;2;255;92;92m"  # Rojo intenso (En directo)
C_GRIS = "\033[38;2;156;163;175m"     # Gris neutro
C_CIAN = "\033[38;2;96;165;250m"      # Azul claro para métricas

ANCHO = 82  # Ancho total del marcador (80 columnas interiores + 2 bordes)


def nombre_equipo(campo, max_len=22):
    if isinstance(campo, dict):
        nombre = campo.get("name", "Desconocido")
    else:
        nombre = str(campo) if campo else "Desconocido"
    return nombre[:max_len]


def formatear_fecha(partido):
    raw_date = str(partido.get("date", ""))
    try:
        dt = datetime.strptime(raw_date[:10], "%Y-%m-%d")
        dia_str = f"{DIAS_SEMANA[dt.weekday()]} {dt.strftime('%d/%m')}"
    except ValueError:
        dia_str = raw_date[:10] or "Sin fecha"

    hora_str = ""
    if "T" in raw_date and len(raw_date) >= 16:
        hora_str = f" {raw_date[11:16]}"
    elif partido.get("time"):
        hora_str = f" {str(partido.get('time'))[:5]}"

    return f"{dia_str}{hora_str}"[:15]


def clasificar_partido(partido):
    estado = str(partido.get("status", "")).lower().strip()
    if estado in ("final", "finished", "ft", "completed", "aet", "pen"):
        return "acabados"
    if estado in ("in_progress", "live", "1h", "2h", "ht", "halftime"):
        return "en_juego"
    return "proximos"


def extraer_goleadores(partidos):
    """Extrae goleadores si el endpoint de partidos los incluye en el JSON."""
    conteo_goles = Counter()
    for p in partidos:
        eventos = p.get("events") or p.get("goals") or p.get("scorers") or []
        if not isinstance(eventos, list):
            continue
        for ev in eventos:
            if isinstance(ev, str) and ev.strip():
                conteo_goles[ev.strip()] += 1
            elif isinstance(ev, dict):
                tipo = str(ev.get("type", "goal")).lower()
                if "goal" in tipo or "scorer" in ev:
                    jugador = ev.get("player") or ev.get("scorer") or ev.get("name")
                    if jugador:
                        conteo_goles[str(jugador).strip()] += 1
    return conteo_goles.most_common(5)


def fila_caja(contenido_coloreado, ancho_visual):
    """Imprime una fila respetando exactamente el borde derecho."""
    relleno = max(0, (ANCHO - 2) - ancho_visual)
    print(f"{C_CORAL}│{RESET}{contenido_coloreado}{' ' * relleno}{C_CORAL}│{RESET}")


def imprimir_banner(lunes, domingo):
    texto = f"  ⚽  LALIGA EA SPORTS  ·  JORNADA SEMANAL ({lunes.strftime('%d/%m')} - {domingo.strftime('%d/%m/%Y')})"
    # El emoji '⚽' ocupa 2 columnas visuales aunque len() lo cuente como 1
    espacios = max(0, ANCHO - (len(texto) + 1))
    subtitulo = "  Resultados en tiempo real, próximos duelos y estadísticas de la jornada"

    print()
    print(f"{BG_LALIGA}{BOLD}{C_BLANCO}{texto}{' ' * espacios}{RESET}")
    print(f"{BG_DARK}{C_GRIS}{subtitulo:<{ANCHO}}{RESET}")


def imprimir_seccion(titulo, icono, partidos, color_acento, mostrar_marcador=True):
    borde_sup = f"{C_CORAL}╭{'─' * (ANCHO - 2)}╮{RESET}"
    borde_med = f"{C_CORAL}├{'─' * (ANCHO - 2)}┤{RESET}"
    borde_inf = f"{C_CORAL}╰{'─' * (ANCHO - 2)}╯{RESET}"

    cab_texto = f" {icono}  {titulo} ({len(partidos)})"
    print(f"\n{borde_sup}")
    fila_caja(f"{BOLD}{color_acento}{cab_texto}{RESET}", len(cab_texto) + 1)
    print(borde_med)

    if not partidos:
        vacio = "   No hay partidos registrados en este bloque."
        fila_caja(f"{C_GRIS}{vacio}{RESET}", len(vacio))
        print(borde_inf)
        return

    for idx, p in enumerate(partidos):
        fecha = formatear_fecha(p)
        local = nombre_equipo(p.get("home_team"), 22)
        visitante = nombre_equipo(p.get("away_team"), 21)
        goles_l = p.get("home_score")
        goles_v = p.get("away_score")
        estado = str(p.get("status", "")).lower()

        if mostrar_marcador and goles_l is not None and goles_v is not None:
            marcador_raw = f" {goles_l} - {goles_v} "
            marcador_fmt = f"{BOLD}{color_acento}{marcador_raw:^11}{RESET}"
        else:
            marcador_fmt = f"{C_ORO}{'VS':^11}{RESET}"

        etiqueta = " [APL]" if estado == "postponed" else ""
        # Ancho visual: 1 + 15 + 3 + 22 + 1 + 11 + 1 + 21 + 5 = 80
        linea = (
            f" {C_GRIS}{fecha:<15}{RESET} │ "
            f"{BOLD}{C_BLANCO}{local:>22}{RESET} "
            f"{marcador_fmt} "
            f"{BOLD}{C_BLANCO}{visitante:<21}{RESET}"
            f"{C_CORAL}{etiqueta:<5}{RESET}"
        )
        fila_caja(linea, 80)

        if idx < len(partidos) - 1:
            sep = f" {'· ' * 39}"
            fila_caja(f"{DIM}{C_GRIS}{sep}{RESET}", len(sep))

    print(borde_inf)


def imprimir_estadisticas_jornada(partidos_semana, acabados, en_juego, proximos):
    borde_sup = f"{C_CORAL}╭{'─' * (ANCHO - 2)}╮{RESET}"
    borde_med = f"{C_CORAL}├{'─' * (ANCHO - 2)}┤{RESET}"
    borde_inf = f"{C_CORAL}╰{'─' * (ANCHO - 2)}╯{RESET}"

    print(f"\n{borde_sup}")
    cab_texto = " 📊  ESTADÍSTICAS DE LA JORNADA (CÁLCULO EN VIVO)"
    fila_caja(f"{BOLD}{C_BLANCO}{cab_texto}{RESET}", len(cab_texto) + 1)
    print(borde_med)

    con_marcador = [
        p for p in (acabados + en_juego)
        if p.get("home_score") is not None and p.get("away_score") is not None
    ]

    if not con_marcador:
        dias_activos = sorted({formatear_fecha(p)[:9] for p in proximos})
        msg1 = f"   Aún no hay partidos finalizados esta semana ({len(proximos)} pendientes)."
        msg2 = f"   Días con jornada: {', '.join(dias_activos) if dias_activos else 'Por confirmar'}"
        fila_caja(f"{C_GRIS}{msg1}{RESET}", len(msg1))
        fila_caja(f"{C_ORO}{msg2[:78]}{RESET}", len(msg2[:78]))
        print(borde_inf)
        return

    total_goles = 0
    vic_local = 0
    empates = 0
    vic_visit = 0
    goles_equipo = Counter()
    mejor_partido = None
    max_goles_partido = -1

    for p in con_marcador:
        gl = int(p["home_score"])
        gv = int(p["away_score"])
        eq_l = nombre_equipo(p.get("home_team"), 20)
        eq_v = nombre_equipo(p.get("away_team"), 20)

        total_goles += gl + gv
        goles_equipo[eq_l] += gl
        goles_equipo[eq_v] += gv

        if gl > gv:
            vic_local += 1
        elif gl < gv:
            vic_visit += 1
        else:
            empates += 1

        if (gl + gv) > max_goles_partido:
            max_goles_partido = gl + gv
            mejor_partido = f"{eq_l} {gl}-{gv} {eq_v}"

    media = total_goles / len(con_marcador)

    resumen_1 = (
        f"   Partidos jugados: {len(con_marcador)}/{len(partidos_semana)}   ·   "
        f"Goles totales: {total_goles}   ·   Media: {media:.2f} goles/partido"
    )
    resumen_1_color = (
        f"   Partidos jugados: {BOLD}{C_BLANCO}{len(con_marcador)}/{len(partidos_semana)}{RESET}   ·   "
        f"Goles totales: {BOLD}{C_VERDE}{total_goles}{RESET}   ·   "
        f"Media: {BOLD}{C_CIAN}{media:.2f}{RESET} goles/partido"
    )
    fila_caja(resumen_1_color, len(resumen_1))

    resumen_2 = (
        f"   1X2 -> Local: {vic_local}  |  Empate: {empates}  |  Visitante: {vic_visit}   ·   "
        f"Más goles: {mejor_partido}"
    )
    resumen_2_color = (
        f"   1X2 -> Local: {BOLD}{C_VERDE}{vic_local}{RESET}  |  "
        f"Empate: {BOLD}{C_ORO}{empates}{RESET}  |  "
        f"Visitante: {BOLD}{C_CIAN}{vic_visit}{RESET}   ·   "
        f"Más goles: {BOLD}{C_BLANCO}{mejor_partido}{RESET}"
    )
    fila_caja(resumen_2_color, len(resumen_2))

    # Top equipos más goleadores de la jornada con barra visual
    top_equipos = [(eq, g) for eq, g in goles_equipo.most_common(5) if g > 0]
    if top_equipos:
        print(borde_med)
        sub = "   EQUIPOS MÁS GOLEADORES DE LA SEMANA"
        fila_caja(f"{BOLD}{C_ORO}{sub}{RESET}", len(sub))

        max_g = top_equipos[0][1]
        for eq, g in top_equipos:
            largo_barra = max(1, int((g / max_g) * 24))
            barra = "█" * largo_barra
            txt_plano = f"   {eq:<22} │ {barra:<24} {g} gol(es)"
            txt_color = (
                f"   {BOLD}{C_BLANCO}{eq:<22}{RESET} │ "
                f"{C_VERDE}{barra:<24}{RESET} {BOLD}{C_BLANCO}{g}{RESET} gol(es)"
            )
            fila_caja(txt_color, len(txt_plano))

    # Goleadores individuales si el JSON de partidos incluye eventos
    goleadores = extraer_goleadores(con_marcador)
    if goleadores:
        print(borde_med)
        sub_g = "   GOLEADORES DESTACADOS DE LA JORNADA"
        fila_caja(f"{BOLD}{C_ORO}{sub_g}{RESET}", len(sub_g))
        for jug, g in goleadores:
            txt_plano = f"   • {jug:<28} {g} gol(es)"
            txt_color = f"   • {BOLD}{C_BLANCO}{jug:<28}{RESET} {BOLD}{C_VERDE}{g}{RESET} gol(es)"
            fila_caja(txt_color, len(txt_plano))

    print(borde_inf)


def obtener_partidos_semana():
    if API_KEY == "TU_API_KEY_AQUI" or not API_KEY.strip():
        print(f"{C_CORAL}⚠️  Error: Sustituye 'TU_API_KEY_AQUI' por tu clave real de API Ninjas.{RESET}")
        return

    hoy = date.today()
    lunes = hoy - timedelta(days=hoy.weekday())
    domingo = lunes + timedelta(days=6)

    imprimir_banner(lunes, domingo)

    headers = {"X-Api-Key": API_KEY}
    partidos_semana = []

    for i in range(7):
        dia_actual = lunes + timedelta(days=i)
        params = {"date": dia_actual.isoformat(), "league": LIGA}

        res = requests.get(URL_PARTIDOS, headers=headers, params=params, timeout=10)
        if res.status_code != 200:
            print(f"\n{C_CORAL}❌ Error HTTP {res.status_code} el día {dia_actual}: {res.text}{RESET}")
            return

        partidos_semana.extend(res.json())

    if not partidos_semana:
        print(f"\n{C_GRIS}No se encontraron partidos de LaLiga para esta semana.{RESET}\n")
        return

    en_juego = [p for p in partidos_semana if clasificar_partido(p) == "en_juego"]
    proximos = [p for p in partidos_semana if clasificar_partido(p) == "proximos"]
    acabados = [p for p in partidos_semana if clasificar_partido(p) == "acabados"]

    if en_juego:
        imprimir_seccion("EN DIRECTO AHORA", "🔴", en_juego, C_ROJO_VIVO, mostrar_marcador=True)

    imprimir_seccion("PRÓXIMOS PARTIDOS (POR VENIR)", "⏳", proximos, C_ORO, mostrar_marcador=False)
    imprimir_seccion("PARTIDOS FINALIZADOS", "🏁", acabados, C_VERDE, mostrar_marcador=True)
    imprimir_estadisticas_jornada(partidos_semana, acabados, en_juego, proximos)
    print()


if __name__ == "__main__":
    obtener_partidos_semana()