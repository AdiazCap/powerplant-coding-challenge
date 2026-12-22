from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def to_decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("Valor decimal inválido") from error


def to_units(value):
    """
    Convierte MW a unidades de 0.1 MW.
    """
    value = to_decimal(value) * 10

    if not value.is_finite():
        raise ValueError("La potencia debe ser finita")

    if value != value.to_integral_value():
        raise ValueError(
            "La potencia debe ser múltiplo de 0.1 MW"
        )

    return int(value)


def calculate_cost(plant, fuels):
    """
    Calcula el coste marginal de producir 1 MWh.
    """
    plant_type = plant["type"]
    efficiency = to_decimal(plant["efficiency"])

    if not efficiency.is_finite() or efficiency <= 0:
        raise ValueError("La eficiencia debe ser positiva y finita")

    if plant_type == "windturbine":
        return 0.0

    if plant_type == "gasfired":
        price = to_decimal(fuels["gas(euro/MWh)"])

    elif plant_type == "turbojet":
        price = to_decimal(fuels["kerosine(euro/MWh)"])

    else:
        raise ValueError(
            f"Tipo de central desconocido: {plant_type}"
        )

    return float(price / efficiency)


def sort_powerplants(powerplants, fuels):
    """
    Ordena las centrales por coste marginal.
    """
    return sorted(
        powerplants,
        key=lambda plant: calculate_cost(plant, fuels)
    )


def calculate_wind_power(plant, fuels):
    """
    Calcula la potencia eólica disponible.
    """
    if plant["type"] != "windturbine":
        return 0.0

    wind = to_decimal(fuels["wind(%)"])

    if not wind.is_finite() or not 0 <= wind <= 100:
        raise ValueError(
            "El porcentaje de viento debe estar entre 0 y 100"
        )

    power = (
        to_decimal(plant["pmax"]) * wind / 100
    )

    power = power.quantize(
        Decimal("0.1"),
        rounding=ROUND_HALF_UP
    )

    return float(power)


def calculate_remaining_load(load, powerplants, fuels):
    """
    Calcula la demanda restante utilizando
    toda la producción eólica disponible.
    """
    wind_power = sum(
        to_decimal(calculate_wind_power(plant, fuels))
        for plant in powerplants
        if plant["type"] == "windturbine"
    )

    return float(to_decimal(load) - wind_power)


def optimize_production(data):
    """
    Encuentra el plan de producción de menor coste.

    Evalúa combinaciones de centrales encendidas
    y apagadas y distribuye la producción entre
    las centrales activas por coste marginal.
    """

    load = to_units(data["load"])
    fuels = data["fuels"]
    powerplants = data["powerplants"]

    # Validar precios de combustibles
    fuel_prices = [
        "gas(euro/MWh)",
        "kerosine(euro/MWh)",
        "co2(euro/ton)"
    ]

    for fuel in fuel_prices:
        try:
            price = to_decimal(fuels[fuel])
        except KeyError as error:
            raise ValueError(
                f"Falta el precio de combustible: {fuel}"
            ) from error

        if not price.is_finite() or price < 0:
            raise ValueError(
                f"El precio de {fuel} no puede ser negativo ni infinito"
            )

    if load < 0:
        raise ValueError("La demanda no puede ser negativa")

    try:
        wind_percentage = to_decimal(fuels["wind(%)"])
    except KeyError as error:
        raise ValueError(
            "Falta el porcentaje de viento"
        ) from error

    if not 0 <= wind_percentage <= 100:
        raise ValueError(
            "El porcentaje de viento debe estar entre 0 y 100"
        )

    plants = []

    # Preparar las centrales
    for plant in powerplants:

        pmin = to_units(plant["pmin"])
        pmax = to_units(plant["pmax"])

        if pmin < 0 or pmax < pmin:
            raise ValueError(
                f"Potencias inválidas: {plant['name']}"
            )

        plant_type = plant["type"]

        if plant_type == "windturbine":
            available = to_units(
                calculate_wind_power(plant, fuels)
            )

            if available > pmax:
                raise ValueError(
                    f"Potencia eólica inválida: {plant['name']}"
                )

            # La eólica produce su disponibilidad
            # completa cuando está encendida.
            minimum = available
            maximum = available

        else:
            minimum = pmin
            maximum = pmax

        plants.append({
            "name": plant["name"],
            "type": plant_type,
            "pmin": minimum,
            "pmax": maximum,
            "cost": to_decimal(
                calculate_cost(plant, fuels)
            )
        })

    n = len(plants)

    best_plan = None
    best_cost = None

    # Explorar todas las combinaciones de encendido
    for mask in range(1 << n):

        production = [0] * n
        active = []

        minimum_total = 0
        maximum_total = 0

        for i, plant in enumerate(plants):

            if mask & (1 << i):

                production[i] = plant["pmin"]
                active.append(i)

                minimum_total += plant["pmin"]
                maximum_total += plant["pmax"]

        # Descartar combinaciones imposibles
        if not minimum_total <= load <= maximum_total:
            continue

        remaining = load - minimum_total

        # Distribuir producción adicional
        # comenzando por las centrales más baratas
        active.sort(
            key=lambda i: (plants[i]["cost"], i)
        )

        for i in active:

            plant = plants[i]

            available = (
                plant["pmax"] - production[i]
            )

            additional = min(remaining, available)

            production[i] += additional
            remaining -= additional

            if remaining == 0:
                break

        if remaining != 0:
            continue

        # Calcular el coste total
        total_cost = sum(
            Decimal(production[i])
            * plants[i]["cost"]
            / 10
            for i in range(n)
        )

        # Conservar la solución más económica
        if best_cost is None or total_cost < best_cost:

            best_cost = total_cost
            best_plan = production.copy()

    if best_plan is None:
        raise ValueError(
            "No existe un plan de producción válido"
        )

    # Construir la respuesta
    result = []

    ordered_indices = sorted(
        range(n),
        key=lambda i: (plants[i]["cost"], i)
    )

    for i in ordered_indices:

        plant = plants[i]

        result.append({
            "name": plant["name"],
            "p": best_plan[i] / 10
        })

    return result