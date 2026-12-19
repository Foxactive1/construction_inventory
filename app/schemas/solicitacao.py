from datetime import datetime
from typing import Optional

from pydantic import ConfigDict, model_validator

from app.models.solicitacao import StatusSolicitacao
from app.schemas.base import (
    Decimal12Positivo,
    IdPositivo,
    InputModel,
    ResponseModel,
    UpdateModel,
)


class SolicitacaoMaterialCreate(InputModel):
    obra_id: IdPositivo
    material_id: IdPositivo
    quantidade: Decimal12Positivo
    justificativa: Optional[str] = None
    # Server-derived fields, accepted only in their initial state for
    # client compatibility: the requester comes from the JWT and the
    # status flow (aprovar/recusar/atender) owns transitions.
    usuario_id: Optional[int] = None
    status: StatusSolicitacao = StatusSolicitacao.PENDENTE
    aprovado_por: Optional[int] = None

    @model_validator(mode="after")
    def _estado_inicial(self):
        if self.status is not StatusSolicitacao.PENDENTE or self.aprovado_por is not None:
            raise ValueError(
                "Nova solicitação nasce pendente e sem aprovador; "
                "use os endpoints de aprovar/recusar/atender."
            )
        return self


class SolicitacaoMaterialUpdate(UpdateModel):
    """Generic edit: only quantidade/justificativa, only while pendente
    (enforced in the service). status/aprovado_por/obra/material are
    not editable here (extra=forbid rejects them with 422)."""

    nullable_fields = frozenset({"justificativa"})

    quantidade: Optional[Decimal12Positivo] = None
    justificativa: Optional[str] = None


class SolicitacaoMaterialResponse(ResponseModel):
    id: int
    obra_id: int
    usuario_id: int
    material_id: int
    quantidade: Decimal12Positivo
    justificativa: Optional[str] = None
    status: StatusSolicitacao
    aprovado_por: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)


# Backwards-compatible alias.
SolicitacaoMaterialBase = SolicitacaoMaterialCreate
