import json
from pathlib import Path

import pytest

from app.optimizer import optimize_production


PAYLOADS = Path("example_payloads")


def load_payload(filename):
    with open(PAYLOADS / filename, encoding="utf-8") as file:
        return json.load(file)


@pytest.mark.parametrize(
    "filename",
    ["payload1.json", "payload2.json", "payload3.json"]
)
def test_official_payloads(filename):
    """Los tres ejemplos deben cubrir exactamente la demanda."""

    data = load_payload(filename)
    result = optimize_production(data)

    total = sum(round(plant["p"] * 10) for plant in result)

    assert total == round(data["load"] * 10)


@pytest.mark.parametrize(
    "filename",
    ["payload1.json", "payload2.json", "payload3.json"]
)
def test_power_limits(filename):
    """Las centrales deben respetar sus límites de producción."""

    data = load_payload(filename)
    result = optimize_production(data)

    production = {
        plant["name"]: plant["p"]
        for plant in result
    }

    for plant in data["powerplants"]:
        power = production[plant["name"]]

        assert power >= 0

        if power > 0 and plant["type"] != "windturbine":
            assert plant["pmin"] <= power <= plant["pmax"]

        if plant["type"] == "windturbine":
            expected = round(
                plant["pmax"] * data["fuels"]["wind(%)"] / 100,
                1
            )
            assert power in (0, expected)


def test_wind_must_be_switched_off():
    """Una eólica debe apagarse si impide cubrir la demanda."""

    data = {
        "load": 120,
        "fuels": {
            "gas(euro/MWh)": 13.4,
            "kerosine(euro/MWh)": 50.8,
            "co2(euro/ton)": 20,
            "wind(%)": 100
        },
        "powerplants": [
            {
                "name": "gas1",
                "type": "gasfired",
                "efficiency": 0.5,
                "pmin": 100,
                "pmax": 200
            },
            {
                "name": "wind1",
                "type": "windturbine",
                "efficiency": 1,
                "pmin": 0,
                "pmax": 90
            }
        ]
    }

    result = optimize_production(data)
    production = {p["name"]: p["p"] for p in result}

    assert production["gas1"] == 120
    assert production["wind1"] == 0


def test_impossible_load():
    """Debe producirse un error si no existe solución."""

    data = {
        "load": 500,
        "fuels": {
            "gas(euro/MWh)": 13.4,
            "kerosine(euro/MWh)": 50.8,
            "co2(euro/ton)": 20,
            "wind(%)": 0
        },
        "powerplants": [
            {
                "name": "gas1",
                "type": "gasfired",
                "efficiency": 0.5,
                "pmin": 100,
                "pmax": 200
            }
        ]
    }

    with pytest.raises(ValueError):
        optimize_production(data)


def test_production_precision():
    """Todas las producciones deben ser múltiplos de 0.1 MW."""

    data = load_payload("payload3.json")
    result = optimize_production(data)

    for plant in result:
        assert round(plant["p"] * 10) == pytest.approx(
            plant["p"] * 10
        )


def test_negative_gas_price():
    """No debe aceptar precios negativos de combustible."""

    data = load_payload("payload1.json")
    data["fuels"]["gas(euro/MWh)"] = -10

    with pytest.raises(ValueError):
        optimize_production(data)