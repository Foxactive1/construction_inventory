# app/services/material.py
import re
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload
from app.models import (
    CategoriaMaterial, UnidadeMedida, Material, Fornecedor
)
from app.schemas import (
    CategoriaMaterialCreate, CategoriaMaterialUpdate,
    UnidadeMedidaCreate, UnidadeMedidaUpdate,
    MaterialCreate, MaterialUpdate,
    FornecedorCreate, FornecedorUpdate,
)
from app.services.base import BaseService
from app.services.exceptions import NotFoundError, ValidationError, DuplicateError


# --- Categoria ---
class CategoriaMaterialService(BaseService[CategoriaMaterial, CategoriaMaterialCreate, CategoriaMaterialUpdate]):
    def __init__(self, db: Session):
        super().__init__(CategoriaMaterial, db)

    def get_by_nome(self, nome: str) -> CategoriaMaterial:
        obj = self.db.query(self.model).filter(self.model.nome == nome).first()
        if not obj:
            raise NotFoundError(f"Categoria com nome {nome} não encontrada.")
        return obj

    def create(self, data: CategoriaMaterialCreate) -> CategoriaMaterial:
        """CORREÇÃO: Verifica duplicidade de nome antes de criar."""
        existente = (
            self.db.query(CategoriaMaterial)
            .filter(func.lower(CategoriaMaterial.nome) == data.nome.strip().lower())
            .first()
        )
        if existente:
            raise DuplicateError(f"Categoria '{data.nome}' já existe.")
        return super().create(data)

    def update(self, id: int, data: CategoriaMaterialUpdate) -> CategoriaMaterial:
        """CORREÇÃO: Verifica duplicidade se nome estiver sendo alterado."""
        update_data = data.model_dump(exclude_unset=True)
        if "nome" in update_data:
            existente = (
                self.db.query(CategoriaMaterial)
                .filter(func.lower(CategoriaMaterial.nome) == update_data["nome"].strip().lower(), CategoriaMaterial.id != id)
                .first()
            )
            if existente:
                raise DuplicateError(f"Categoria '{update_data['nome']}' já existe.")
        return super().update(id, data)


# --- Unidade ---
class UnidadeMedidaService(BaseService[UnidadeMedida, UnidadeMedidaCreate, UnidadeMedidaUpdate]):
    def __init__(self, db: Session):
        super().__init__(UnidadeMedida, db)

    def get_by_sigla(self, sigla: str) -> UnidadeMedida:
        obj = self.db.query(self.model).filter(self.model.sigla == sigla).first()
        if not obj:
            raise NotFoundError(f"Unidade com sigla {sigla} não encontrada.")
        return obj

    def create(self, data: UnidadeMedidaCreate) -> UnidadeMedida:
        """CORREÇÃO: Verifica duplicidade de sigla antes de criar."""
        existente = (
            self.db.query(UnidadeMedida)
            .filter(func.lower(UnidadeMedida.sigla) == data.sigla.strip().lower())
            .first()
        )
        if existente:
            raise DuplicateError(f"Unidade com sigla '{data.sigla}' já existe.")
        return super().create(data)

    def update(self, id: int, data: UnidadeMedidaUpdate) -> UnidadeMedida:
        """CORREÇÃO: Verifica duplicidade se sigla estiver sendo alterada."""
        update_data = data.model_dump(exclude_unset=True)
        if "sigla" in update_data:
            existente = (
                self.db.query(UnidadeMedida)
                .filter(func.lower(UnidadeMedida.sigla) == update_data["sigla"].strip().lower(), UnidadeMedida.id != id)
                .first()
            )
            if existente:
                raise DuplicateError(f"Unidade com sigla '{update_data['sigla']}' já existe.")
        return super().update(id, data)


# --- Material ---
class MaterialService(BaseService[Material, MaterialCreate, MaterialUpdate]):
    def __init__(self, db: Session):
        super().__init__(Material, db)

    def create(self, data: MaterialCreate) -> Material:
        self._validate_relations(data.categoria_id, data.unidade_id)
        # custo_medio is derived from movements, never client-set.
        data = data.model_copy(update={"custo_medio": Decimal("0")})
        
        if data.codigo:
            existente = self.db.query(Material).filter(Material.codigo == data.codigo).first()
            if existente:
                raise DuplicateError(f"Material com código '{data.codigo}' já existe.")
        
        return super().create(data)

    def update(self, id: int, data: MaterialUpdate) -> Material:
        update_data = data.model_dump(exclude_unset=True)
        if "custo_medio" in update_data:
            # Derived/read-only: accepted for compatibility, not applied.
            data = data.model_copy(update={"custo_medio": None})
            update_data.pop("custo_medio")
            # model_copy keeps the field in __pydantic_fields_set__; rebuild
            # without it so BaseService does not write None over the average.
            data = MaterialUpdate(**{k: v for k, v in update_data.items()})
        if "estoque_minimo" in update_data or "estoque_maximo" in update_data:
            current = self.get(id)
            minimo = update_data.get("estoque_minimo", current.estoque_minimo)
            maximo = update_data.get("estoque_maximo", current.estoque_maximo)
            if maximo and minimo > maximo:
                raise ValidationError(
                    "estoque_minimo não pode ser maior que estoque_maximo."
                )
        
        if "codigo" in update_data and update_data["codigo"]:
            existente = (
                self.db.query(Material)
                .filter(Material.codigo == update_data["codigo"], Material.id != id)
                .first()
            )
            if existente:
                raise DuplicateError(f"Material com código '{update_data['codigo']}' já existe.")
        
        # Valida relações se necessário
        cat_id = update_data.get("categoria_id")
        un_id = update_data.get("unidade_id")
        if cat_id is not None or un_id is not None:
            current = self.get(id)
            cat_id = cat_id if cat_id is not None else current.categoria_id
            un_id = un_id if un_id is not None else current.unidade_id
            self._validate_relations(cat_id, un_id)
        
        return super().update(id, data)

    def _validate_relations(self, categoria_id: int, unidade_id: int):
        categoria = self.db.query(CategoriaMaterial).filter(CategoriaMaterial.id == categoria_id).first()
        if not categoria or not categoria.ativo:
            raise NotFoundError(f"Categoria ativa com ID {categoria_id} não encontrada.")
        unidade = self.db.query(UnidadeMedida).filter(UnidadeMedida.id == unidade_id).first()
        if not unidade or not unidade.ativo:
            raise NotFoundError(f"Unidade ativa com ID {unidade_id} não encontrada.")

    def get_by_codigo(self, codigo: str) -> Material:
        obj = self.db.query(self.model).filter(self.model.codigo == codigo).first()
        if not obj:
            raise NotFoundError(f"Material com código {codigo} não encontrado.")
        return obj

    def list_ativos(self, skip: int = 0, limit: int = 100):
        return (
            self.db.query(self.model)
            .options(selectinload(Material.categoria), selectinload(Material.unidade))
            .filter(self.model.ativo.is_(True))
            .order_by(self.model.id.desc())
            .offset(max(int(skip), 0))
            .limit(min(max(int(limit), 1), 1000))
            .all()
        )


# --- Fornecedor ---
class FornecedorService(BaseService[Fornecedor, FornecedorCreate, FornecedorUpdate]):
    def __init__(self, db: Session):
        super().__init__(Fornecedor, db)

    def _validar_cnpj(self, cnpj: str) -> bool:
        """Valida formato e dígitos verificadores do CNPJ."""
        cnpj = re.sub(r"[^0-9A-Za-z]", "", cnpj or "").upper()
        if len(cnpj) != 14 or not cnpj[:12].isalnum() or not cnpj[12:].isdigit():
            return False
        if cnpj == cnpj[0] * 14:
            return False

        # Receita Federal: ASCII - 48 (A=17 ... Z=42), módulo 11.
        def calc_dv(value, pos):
            pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2] if pos == 1 else [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
            soma = sum((ord(value[i]) - 48) * pesos[i] for i in range(len(pesos)))
            resto = soma % 11
            return 0 if resto < 2 else 11 - resto

        return calc_dv(cnpj, 1) == int(cnpj[12]) and calc_dv(cnpj, 2) == int(cnpj[13])

    def create(self, data: FornecedorCreate) -> Fornecedor:
        """CORREÇÃO: Valida CNPJ antes de criar."""
        cnpj = re.sub(r"[^0-9A-Za-z]", "", data.cnpj or "").upper()
        if not self._validar_cnpj(cnpj):
            raise ValidationError("CNPJ inválido.")
        data = data.model_copy(update={
            "cnpj": cnpj,
            "email": str(data.email).strip().lower() if data.email else None,
        })

        existente = self.db.query(Fornecedor).filter(Fornecedor.cnpj == cnpj).first()
        if existente:
            raise DuplicateError(f"Fornecedor com CNPJ {data.cnpj} já existe.")
        
        return super().create(data)

    def update(self, id: int, data: FornecedorUpdate) -> Fornecedor:
        """CORREÇÃO: Valida CNPJ se estiver sendo alterado."""
        update_data = data.model_dump(exclude_unset=True)
        if "cnpj" in update_data and update_data["cnpj"]:
            cnpj = re.sub(r"[^0-9A-Za-z]", "", update_data["cnpj"]).upper()
            if not self._validar_cnpj(cnpj):
                raise ValidationError("CNPJ inválido.")
            existente = (
                self.db.query(Fornecedor)
                .filter(Fornecedor.cnpj == cnpj, Fornecedor.id != id)
                .first()
            )
            if existente:
                raise DuplicateError("Já existe fornecedor cadastrado com este CNPJ.")
            data = data.model_copy(update={"cnpj": cnpj})
        if update_data.get("email"):
            data = data.model_copy(update={"email": str(update_data["email"]).strip().lower()})
        return super().update(id, data)

    def get_by_cnpj(self, cnpj: str) -> Fornecedor:
        obj = self.db.query(self.model).filter(self.model.cnpj == cnpj).first()
        if not obj:
            raise NotFoundError(f"Fornecedor com CNPJ {cnpj} não encontrado.")
        return obj
