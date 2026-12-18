from typing import Optional
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict

class EstoqueBase(BaseModel):
    obra_id: int
    material_id: int
    quantidade: Decimal = Field(default=Decimal(0), ge=0)
    custo_medio: Decimal = Field(default=Decimal(0), ge=0)
class EstoqueCreate(EstoqueBase):
    pass

class EstoqueUpdate(BaseModel):
    quantidade: Optional[Decimal] = Field(None, ge=0)
    custo_medio: Optional[Decimal] = Field(None, ge=0)

class EstoqueResponse(EstoqueBase):
    id: int
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)