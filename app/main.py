import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.optimizer import optimize_production


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Powerplant Production API")


class Powerplant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    type: str
    efficiency: float = Field(gt=0)
    pmin: float = Field(ge=0)
    pmax: float = Field(ge=0)


class ProductionRequest(BaseModel):
    load: float = Field(ge=0)
    fuels: dict[str, float]
    powerplants: list[Powerplant]


@app.post("/productionplan")
def production_plan(request: ProductionRequest):
    try:
        result = optimize_production(
            request.model_dump()
        )

        return result

    except ValueError as error:
        logger.warning("Invalid production request: %s", error)

        raise HTTPException(
            status_code=422,
            detail=str(error)
        ) from error

    except Exception:
        logger.exception("Unexpected production error")

        raise HTTPException(
            status_code=500,
            detail="Internal server error"
        )