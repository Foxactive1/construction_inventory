"""Shared schema bases (audit pacote 3, items 11 and 15).

- Inputs are strict: unknown fields are rejected (``extra="forbid"``),
  strings are stripped, and explicit ``null`` in an update is a 422
  unless the field is declared nullable for that schema.
- Decimals mirror the database columns: ``Numeric(12, 2)`` values
  reject a third decimal place or an 11th integer digit with a clear
  422 instead of overflowing/rounding at the database (500/dilution).
"""
from decimal import Decimal
from typing import Annotated, ClassVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UpdateModel(InputModel):
    """Partial update: omitted = unchanged; explicit null = 422,
    except fields listed in ``nullable_fields`` (genuinely optional
    columns such as ``descricao`` or ``responsavel_id``)."""

    nullable_fields: ClassVar[frozenset] = frozenset()

    @model_validator(mode="before")
    @classmethod
    def _reject_explicit_null(cls, data):
        if isinstance(data, dict):
            for key, value in data.items():
                if value is None and key not in cls.nullable_fields:
                    raise ValueError(
                        f"Campo '{key}' não pode ser nulo; omita o campo para não alterá-lo."
                    )
        return data


class ResponseModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# Numeric(12, 2) mirrors.
Decimal12 = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
Decimal12Positivo = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Decimal12NaoNegativo = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
# Numeric(10, 2) mirrors (material estoque_minimo/maximo).
Decimal10NaoNegativo = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]

IdPositivo = Annotated[int, Field(gt=0)]


# Passwords are never stripped; length bounds mirror the service policy.
Senha = Annotated[str, StringConstraints(min_length=12, max_length=128, strip_whitespace=False)]
