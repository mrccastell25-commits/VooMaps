
import json
import os
import urllib.parse
import urllib.request
from urllib.error import HTTPError, URLError
from datetime import datetime, timezone
from pathlib import Path

TOKEN_URL = (
    "https://auth.opensky-network.org/auth/realms/opensky-network/"
    "protocol/openid-connect/token"
)

API_URL = "https://opensky-network.org/api/states/all"

# Região de Porto Alegre e arredores
BOUNDS = {
    "lamin": -30.35,
    "lomin": -51.55,
    "lamax": -29.65,
    "lomax": -50.75
}


def request_json(url, data=None, headers=None):
    req = urllib.request.Request(
        url,
        data=data,
        headers=headers or {},
        method="POST" if data is not None else "GET"
    )

    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def get_access_token():
    client_id = os.environ["OPENSKY_CLIENT_ID"]
    client_secret = os.environ["OPENSKY_CLIENT_SECRET"]

    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret
    }).encode("utf-8")

    result = request_json(
        TOKEN_URL,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded"
        }
    )

    return result["access_token"]


def fetch_aircraft(token):
    query = urllib.parse.urlencode(BOUNDS)
    url = f"{API_URL}?{query}"

    result = request_json(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json"
        }
    )

    aircraft = []

    for state in result.get("states") or []:
        # Sem coordenadas não é possível posicionar no mapa.
        if state[5] is None or state[6] is None:
            continue

        aircraft.append({
            "icao24": state[0],
            "callsign": (state[1] or "").strip(),
            "country": state[2],
            "time_position": state[3],
            "last_contact": state[4],
            "longitude": state[5],
            "latitude": state[6],
            "baro_altitude_m": state[7],
            "on_ground": state[8],
            "velocity_ms": state[9],
            "track_deg": state[10],
            "vertical_rate_ms": state[11],
            "geo_altitude_m": state[13],
            "squawk": state[14],
            "position_source": state[16]
        })

    return aircraft, result.get("time")


def main():
    print("Autenticando no OpenSky...")
    token = get_access_token()

    print("Consultando aeronaves na região de Porto Alegre...")
    aircraft, api_time = fetch_aircraft(token)

    output = {
        "source": "OpenSky Network",
        "region": "Porto Alegre, RS, Brazil",
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "api_timestamp": api_time,
        "count": len(aircraft),
        "bounds": BOUNDS,
        "aircraft": aircraft
    }

    output_path = Path("data/flights.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"Concluído: {len(aircraft)} aeronaves encontradas.")
    print(f"Arquivo atualizado: {output_path}")


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        print(f"Erro HTTP OpenSky: {error.code} - {error.reason}")
        if error.code == 429:
            print("Limite de créditos atingido. Aguarde a reposição.")
        raise
    except (URLError, KeyError, ValueError) as error:
        print(f"Erro na consulta: {error}")
        raise
