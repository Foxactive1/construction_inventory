# app/api/v1/endpoints/materiais.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import logging

from sqlalchemy.orm import selectinload

from app.api.deps import clamp_pagination, get_db, get_current_active_user, require_almoxarife_or_above
from app.core.roles import OPERADOR_LEVEL, role_level
from app.models import CategoriaMaterial, Material, UnidadeMedida
from app.schemas import (
    MaterialCreate, MaterialUpdate, MaterialResponse,
    CategoriaMaterialCreate, CategoriaMaterialUpdate, CategoriaMaterialResponse,
    UnidadeMedidaCreate, UnidadeMedidaUpdate, UnidadeMedidaResponse
)
from app.services import (
    MaterialService,
    CategoriaMaterialService,
    UnidadeMedidaService
)
from app.services.exceptions import NotFoundError, DuplicateError, ValidationError

logger = logging.getLogger("materiais")


def _material_sem_custo(material):
    dados = MaterialResponse.model_validate(material).model_dump()
    dados["custo_medio"] = None
    return dados

router = APIRouter()

# =============================================
# 1. CATEGORIAS (rotas fixas - devem vir primeiro!)
# =============================================
@router.get("/categorias", response_model=List[CategoriaMaterialResponse])
def list_categorias(
    skip: int = 0,
    limit: int = 100,
    ativos: bool = True,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Lista categorias (ativas por padrão; soft delete via ativo)."""
    skip, limit = clamp_pagination(skip, limit)
    query = db.query(CategoriaMaterial)
    if ativos:
        query = query.filter(CategoriaMaterial.ativo.is_(True))
    return query.order_by(CategoriaMaterial.id.desc()).offset(skip).limit(limit).all()

@router.post("/categorias", response_model=CategoriaMaterialResponse, status_code=status.HTTP_201_CREATED)
def create_categoria(
    data: CategoriaMaterialCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Cria uma nova categoria."""
    service = CategoriaMaterialService(db)
    try:
        categoria = service.create(data)
        logger.info(f"Categoria {categoria.id} criada por {current_user.email}")
        return categoria
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

# CORREÇÃO: Adiciona PUT e DELETE para categorias
@router.put("/categorias/{categoria_id}", response_model=CategoriaMaterialResponse)
def update_categoria(
    categoria_id: int,
    data: CategoriaMaterialUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Atualiza uma categoria."""
    service = CategoriaMaterialService(db)
    try:
        categoria = service.update(categoria_id, data)
        logger.info(f"Categoria {categoria_id} atualizada por {current_user.email}")
        return categoria
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/categorias/{categoria_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_categoria(
    categoria_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Remove uma categoria."""
    service = CategoriaMaterialService(db)
    try:
        service.delete(categoria_id)
        logger.info(f"Categoria {categoria_id} deletada por {current_user.email}")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

# =============================================
# 2. UNIDADES (rotas fixas - devem vir primeiro!)
# =============================================
@router.get("/unidades", response_model=List[UnidadeMedidaResponse])
def list_unidades(
    skip: int = 0,
    limit: int = 100,
    ativos: bool = True,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Lista unidades de medida (ativas por padrão)."""
    skip, limit = clamp_pagination(skip, limit)
    query = db.query(UnidadeMedida)
    if ativos:
        query = query.filter(UnidadeMedida.ativo.is_(True))
    return query.order_by(UnidadeMedida.id.desc()).offset(skip).limit(limit).all()

@router.post("/unidades", response_model=UnidadeMedidaResponse, status_code=status.HTTP_201_CREATED)
def create_unidade(
    data: UnidadeMedidaCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Cria uma nova unidade de medida."""
    service = UnidadeMedidaService(db)
    try:
        unidade = service.create(data)
        logger.info(f"Unidade {unidade.id} criada por {current_user.email}")
        return unidade
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

# CORREÇÃO: Adiciona PUT e DELETE para unidades
@router.put("/unidades/{unidade_id}", response_model=UnidadeMedidaResponse)
def update_unidade(
    unidade_id: int,
    data: UnidadeMedidaUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Atualiza uma unidade de medida."""
    service = UnidadeMedidaService(db)
    try:
        unidade = service.update(unidade_id, data)
        logger.info(f"Unidade {unidade_id} atualizada por {current_user.email}")
        return unidade
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.delete("/unidades/{unidade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_unidade(
    unidade_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Remove uma unidade de medida."""
    service = UnidadeMedidaService(db)
    try:
        service.delete(unidade_id)
        logger.info(f"Unidade {unidade_id} deletada por {current_user.email}")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

# =============================================
# 3. MATERIAIS (rotas com parâmetros - devem vir por último!)
# =============================================
@router.get("/", response_model=List[MaterialResponse])
def list_materiais(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Lista materiais; custo_medio só para operador+ (item 4)."""
    service = MaterialService(db)
    materiais = service.get_all(
        skip=skip, limit=limit,
        options=(selectinload(Material.categoria), selectinload(Material.unidade)),
    )
    if role_level(current_user) >= OPERADOR_LEVEL:
        return materiais
    return [_material_sem_custo(m) for m in materiais]

@router.get("/{material_id}", response_model=MaterialResponse)
def get_material(
    material_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user),
):
    """Obtém um material por ID."""
    service = MaterialService(db)
    try:
        material = service.get(material_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    if role_level(current_user) >= OPERADOR_LEVEL:
        return material
    return _material_sem_custo(material)

@router.post("/", response_model=MaterialResponse, status_code=status.HTTP_201_CREATED)
def create_material(
    data: MaterialCreate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Cria um novo material."""
    service = MaterialService(db)
    try:
        material = service.create(data)
        logger.info(f"Material {material.id} criado por {current_user.email}")
        return material
    except (NotFoundError, DuplicateError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

@router.put("/{material_id}", response_model=MaterialResponse)
def update_material(
    material_id: int,
    data: MaterialUpdate,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Atualiza um material."""
    service = MaterialService(db)
    try:
        material = service.update(material_id, data)
        logger.info(f"Material {material_id} atualizado por {current_user.email}")
        return material
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=str(e))

@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(
    material_id: int,
    db: Session = Depends(get_db),
    current_user = Depends(require_almoxarife_or_above),
):
    """Remove um material."""
    service = MaterialService(db)
    try:
        service.delete(material_id)
        logger.info(f"Material {material_id} deletado por {current_user.email}")
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
