import json
from pathlib import Path
from app.optimizer import (calculate_cost, calculate_remaining_load, sort_powerplants, calculate_wind_power, optimize_production)

# Leer el JSON de ejemplo
payload_path = Path("example_payloads/payload3.json")

with open(payload_path, encoding="utf-8") as file:
    data = json.load(file)

fuels = data["fuels"]
powerplants = data["powerplants"]

# 1. Calcular costes
print("\nCoste de cada central:")

for plant in powerplants:
    cost = calculate_cost(plant, fuels)
    print(f"{plant['name']}: {cost:.2f} €/MWh")

# 2. Ordenar centrales por coste
print("\nCentrales ordenadas por coste:")

sorted_plants = sort_powerplants(powerplants, fuels)

for plant in sorted_plants:
    cost = calculate_cost(plant, fuels)
    print(f"{plant['name']}: {cost:.2f} €/MWh")

# 3. Calcular producción eólica
print("\nProducción disponible de las centrales eólicas:")

for plant in powerplants:
    if plant["type"] == "windturbine":
        power = calculate_wind_power(plant, fuels)
        print(f"{plant['name']}: {power:.1f} MW")

# 4. Calcular demanda restante
print("\nDemanda restante:")

remaining_load = calculate_remaining_load(
    data["load"],
    powerplants,
    fuels
)

print(f"Demanda total: {data['load']} MW")
print(f"Demanda restante: {remaining_load:.1f} MW")

# 5. Calcular el plan de producción optimizado
print("\nPlan de producción optimizado:")

result = optimize_production(data)

total = 0

for plant in result:
    print(f"{plant['name']}: {plant['p']:.1f} MW")
    total += plant["p"]

print(f"\nProducción total: {total:.1f} MW")
print(f"Demanda solicitada: {data['load']} MW")

assert round(total, 1) == data["load"], (
    "ERROR: La producción no coincide con la demanda"
)

print("VALIDACIÓN CORRECTA: La producción cubre la demanda.")