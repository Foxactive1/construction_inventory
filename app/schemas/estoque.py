from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import ConfigDict

from app.schemas.base import (
    Decimal12NaoNegativo,
    IdPositivo,
    InputModel,
    UpdateModel,
)


class EstoqueBase(InputModel):
    obra_id: IdPositivo
    material_id: IdPositivo
    quantidade: Decimal12NaoNegativo = Decimal(0)
    custo_medio: Decimal12NaoNegativo = Decimal(0)


class EstoqueCreate(EstoqueBase):
    pass


class EstoqueUpdate(UpdateModel):
    quantidade: Optional[Decimal12NaoNegativo] = None
    custo_medio: Optional[Decimal12NaoNegativo] = None


class EstoqueResponse(EstoqueBase):
    # Masked to null below operador level.
    custo_medio: Optional[Decimal12NaoNegativo] = None
    id: int
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True, extra="ignore")
