from datetime import datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict
from app.models.inventario import StatusContagem

# ItemContagemInventario
class ItemContagemInventarioBase(BaseModel):
    material_id: int
    quantidade_sistema: Decimal = Field(..., ge=0)
    quantidade_contada: Decimal = Field(..., ge=0)
    diferenca: Decimal = Field(default=0)

class ItemContagemInventarioCreate(ItemContagemInventarioBase):
    pass

class ItemContagemInventarioUpdate(BaseModel):
    material_id: Optional[int] = None
    quantidade_sistema: Optional[Decimal] = Field(None, ge=0)
    quantidade_contada: Optional[Decimal] = Field(None, ge=0)
    diferenca: Optional[Decimal] = None

class ItemContagemInventarioResponse(ItemContagemInventarioBase):
    id: int
    model_config = ConfigDict(from_attributes=True)

# ContagemInventario
class ContagemInventarioBase(BaseModel):
    obra_id: int
    usuario_id: int
    status: StatusContagem = StatusContagem.ABERTA
    observacao: Optional[str] = None

class ContagemInventarioCreate(ContagemInventarioBase):
    itens: List[ItemContagemInventarioCreate] = Field(..., min_length=1)

class ContagemInventarioUpdate(BaseModel):
    obra_id: Optional[int] = None
    usuario_id: Optional[int] = None
    status: Optional[StatusContagem] = None
    observacao: Optional[str] = None
    data_fim: Optional[datetime] = None

class ContagemInventarioResponse(ContagemInventarioBase):
    id: int
    data_inicio: datetime
    data_fim: Optional[datetime]
    itens: List[ItemContagemInventarioResponse] = []
    model_config = ConfigDict(from_attributes=True)