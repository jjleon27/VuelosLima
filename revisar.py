"""Revisa vuelos SCL-LIM en Google Flights (via SerpApi) y agrega los precios a precios.csv."""
import csv, json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

FIN = "2027-01-30"
# (ida, vuelta, horas de salida de la vuelta). "15,23" = desde las 15:00.
SIEMPRE = [("2027-02-02", "2027-02-08", None), ("2027-02-01", "2027-02-08", None)]
UNA_AL_DIA = [("2027-02-02", "2027-02-07", "15,23"), ("2027-02-01", "2027-02-07", "15,23")]
AEROLINEAS = {"latam": "LATAM", "jetsmart": "JetSMART", "sky": "SKY"}
COLUMNAS = ["revisado", "ida", "vuelta", "aerolinea", "precio_clp", "escalas", "hora_ida", "detalle"]
ARCHIVO = "precios.csv"


def consultar(ida, vuelta, horas, clave):
    q = {"engine": "google_flights", "departure_id": "SCL", "arrival_id": "LIM", "type": 1,
         "outbound_date": ida, "return_date": vuelta, "currency": "CLP", "gl": "cl", "hl": "es-419",
         "adults": 1, "sort_by": 2, "deep_search": "true", "show_hidden": "true", "api_key": clave}
    if horas:
        q["return_times"] = horas
    try:
        with urllib.request.urlopen("https://serpapi.com/search.json?" + urllib.parse.urlencode(q), timeout=120) as r:
            datos = json.load(r)
    except urllib.error.HTTPError as e:  # sin mostrar la URL, que lleva la clave
        raise RuntimeError(f"SerpApi respondio {e.code}") from None
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        raise RuntimeError(f"Fallo la conexion ({type(e).__name__})") from None
    if datos.get("error"):
        raise RuntimeError(str(datos["error"])[:200].replace(clave, "***"))
    return datos


def aerolinea(vuelo):
    nombres = {next((v for k, v in AEROLINEAS.items() if k in t["airline"].lower()), None) for t in vuelo["flights"]}
    return nombres.pop() if len(nombres) == 1 else None


def elegir(datos):
    """El mas barato directo y el mas barato con escala (si cuesta menos), por aerolinea."""
    mejor = {}
    for v in datos.get("best_flights", []) + datos.get("other_flights", []):
        a = aerolinea(v) if v.get("flights") else None
        if not a or not isinstance(v.get("price"), int):
            continue
        k = (a, len(v["flights"]) > 1)
        if k not in mejor or v["price"] < mejor[k]["price"]:
            mejor[k] = v
    return [(a, v) for (a, escala), v in sorted(mejor.items())
            if not escala or (a, False) not in mejor or v["price"] < mejor[(a, False)]["price"]]


def main():
    ahora = datetime.now(ZoneInfo("America/Santiago"))
    if ahora.strftime("%Y-%m-%d") >= FIN:
        print("El seguimiento termino.")
        return 0
    clave = os.environ.get("SERPAPI_KEY", "").strip()
    if not clave:
        print("Falta el secreto SERPAPI_KEY.")
        return 1
    combos = SIEMPRE + (UNA_AL_DIA if os.environ.get("COMPLETO") == "1" else [])
    filas, fallas = [], 0
    for ida, vuelta, horas in combos:
        try:
            elegidos = elegir(consultar(ida, vuelta, horas, clave))
        except RuntimeError as e:
            fallas += 1
            print(f"{ida} / {vuelta}: {e}")
            continue
        for a, v in elegidos:
            detalle = "; ".join(map(str, v.get("extensions", [])))
            filas.append([ahora.strftime("%Y-%m-%d %H:%M"), ida, vuelta, a, v["price"], len(v["flights"]) - 1,
                          v["flights"][0]["departure_airport"]["time"][-5:], detalle])
        print(f"{ida} / {vuelta}: {len(elegidos)} precios")
    if filas:
        nuevo = not os.path.exists(ARCHIVO)
        with open(ARCHIVO, "a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if nuevo:
                w.writerow(COLUMNAS)
            w.writerows(filas)
    return 1 if fallas == len(combos) else 0


if __name__ == "__main__":
    sys.exit(main())
