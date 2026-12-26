"""Limpieza de los viajes mensuales de BiciMAD (formato CSV con separador ';')."""
import pandas as pd

PATRON_COORD = r"\[\s*(-?\d+\.?\d*)\s*,\s*(-?\d+\.?\d*)\s*\]"


def limpiar_viajes(ruta):
    """Lee un CSV mensual y devuelve (viajes, resumen).

    No borra viajes raros: los marca con columnas booleanas para poder
    contar cuantos se descartan y por que (apartado de calidad de datos).
    """
    v = pd.read_csv(ruta, sep=";", low_memory=False)
    v = v.dropna(how="all")
    v = v.drop(columns=["idTrip"], errors="ignore")  # solo algunos meses de 2022 la traen
    n_filas = len(v)

    v = v.drop_duplicates().reset_index(drop=True)
    n_duplicados = n_filas - len(v)

    # Columnas de estacion y anclaje: algunos meses mezclan numeros y texto.
    # Se convierten a numero y se cuenta cuantos valores no eran numericos.
    n_no_numericos = 0
    for c in ["station_unlock", "dock_unlock", "station_lock", "dock_lock"]:
        original = v[c]
        convertido = pd.to_numeric(original, errors="coerce")
        n_no_numericos += int((convertido.isna() & original.notna()).sum())
        v[c] = convertido

    # Tipos
    for c in ["fecha", "unlock_date", "lock_date"]:
        v[c] = pd.to_datetime(v[c])
    v["idBike"] = v["idBike"].astype(int)
    v["fleet"] = v["fleet"].astype(int)

    # Coordenadas en columnas numericas
    for lado in ["unlock", "lock"]:
        xy = v[f"geolocation_{lado}"].str.extract(PATRON_COORD)
        v[f"lon_{lado}"] = xy[0].astype(float)
        v[f"lat_{lado}"] = xy[1].astype(float)

    # Numero de estacion (el que va antes del guion en el nombre), en mayusculas
    for lado in ["unlock", "lock"]:
        v[f"num_{lado}"] = (
            v[f"{lado}_station_name"].str.split(" - ").str[0].str.strip().str.upper()
        )

    # Marcas de calidad
    v["duracion_calc"] = (v["lock_date"] - v["unlock_date"]).dt.total_seconds() / 60
    v["desfase_min"] = v["duracion_calc"] - v["trip_minutes"]
    v["desfase"] = v["desfase_min"].abs() > 1
    v["microviaje"] = v["trip_minutes"] < 1
    v["viaje_largo"] = v["trip_minutes"] > 24 * 60
    v["sin_estacion_origen"] = v["unlocktype"] == "FREE"
    v["sin_estacion_destino"] = v["locktype"] == "FREE"
    v["viaje_valido"] = ~v["microviaje"] & ~v["viaje_largo"]

    resumen = {
        "filas_brutas": n_filas,
        "duplicados_eliminados": n_duplicados,
        "viajes_tras_duplicados": len(v),
        "microviajes": int(v["microviaje"].sum()),
        "viajes_largos": int(v["viaje_largo"].sum()),
        "desfase_fechas": int(v["desfase"].sum()),
        "estacion_no_numerica": n_no_numericos,
        "sin_estacion_origen": int(v["sin_estacion_origen"].sum()),
        "sin_estacion_destino": int(v["sin_estacion_destino"].sum()),
        "viajes_validos": int(v["viaje_valido"].sum()),
    }
    return v, resumen