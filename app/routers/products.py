from math import ceil

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..docs import errors
from ..deps import APIError, cache, write_user
from ..models import Product, User, now
from ..schemas import ProductCreate, ProductOut, ProductUpdate

router = APIRouter(prefix="/api/products", tags=["Products"])


def find_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if not product:
        raise APIError(404, f"Product with ID {product_id} not found")
    return product


@router.get("",
    summary="Daftar produk (cari, filter, pagination)", responses=errors(400))
def index(search: str | None = None, category: str | None = None,
          limit: int = Query(10, ge=1, le=100), page: int = Query(1, ge=1, le=1_000_000),
          db: Session = Depends(get_db)):
    def load():
        filters = []
        if search:
            filters.append(Product.title.contains(search, autoescape=True))
        if category:
            filters.append(Product.category == category)
        total = db.scalar(select(func.count()).select_from(Product).where(*filters))
        rows = db.scalars(select(Product).where(*filters)
                          .order_by(Product.created_at.desc(), Product.id.desc())
                          .limit(limit).offset((page - 1) * limit))
        return {
            "success": True,
            "data": [ProductOut.model_validate(p).model_dump(mode="json") for p in rows],
            "meta": {"total": total, "per_page": limit, "current_page": page,
                     "last_page": max(ceil(total / limit), 1)},
        }

    return cache.remember(("list", search, category, limit, page), load)


@router.get("/{product_id}",
    summary="Detail produk", responses=errors(400, 404))
def show(product_id: int, db: Session = Depends(get_db)):
    def load():
        return ProductOut.model_validate(find_or_404(db, product_id)).model_dump(mode="json")

    return {"success": True, "data": cache.remember(("product", product_id), load)}


@router.post("", status_code=201,
    summary="Tambah produk", responses=errors(400, 401, 429))
def store(body: ProductCreate, user: User = Depends(write_user), db: Session = Depends(get_db)):
    product = Product(**body.model_dump(), created_by=user.name, created_by_id=user.id,
                      updated_by=user.name, updated_by_id=user.id)
    db.add(product)
    db.commit()
    db.refresh(product)
    cache.flush()
    return {"success": True, "message": "Product created successfully",
            "data": ProductOut.model_validate(product)}


@router.put("/{product_id}",
    summary="Ubah produk (boleh sebagian field)", responses=errors(400, 401, 404, 429))
def update(product_id: int, body: ProductUpdate, user: User = Depends(write_user),
           db: Session = Depends(get_db)):
    product = find_or_404(db, product_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    product.updated_by, product.updated_by_id, product.updated_at = user.name, user.id, now()
    db.commit()
    db.refresh(product)
    cache.flush()
    return {"success": True, "message": "Product updated successfully",
            "data": ProductOut.model_validate(product)}


@router.delete("/{product_id}",
    summary="Hapus produk", responses=errors(400, 401, 404, 429))
def destroy(product_id: int, user: User = Depends(write_user), db: Session = Depends(get_db)):
    db.delete(find_or_404(db, product_id))
    db.commit()
    cache.flush()
    return {"success": True, "message": "Product deleted successfully"}
