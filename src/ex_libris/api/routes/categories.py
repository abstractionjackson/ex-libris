"""Category routes: /categories"""

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import CategoryCreate, CategoryRead, CategoryUpdate
from ex_libris.models import Category

router = APIRouter()


@router.get("", response_model=list[CategoryRead])
def list_categories(session: SessionDep) -> list[Category]:
    """Return all categories."""
    return list(session.exec(select(Category).order_by(Category.name)).all())


@router.post("", response_model=CategoryRead, status_code=201)
def create_category(body: CategoryCreate, session: SessionDep) -> Category:
    """Create a new category."""
    category = Category(name=body.name)
    session.add(category)
    session.commit()
    session.refresh(category)
    return category


@router.get("/{category_id}", response_model=CategoryRead)
def get_category(category_id: int, session: SessionDep) -> Category:
    """Return a single category."""
    category = session.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found.")
    return category


@router.patch("/{category_id}", response_model=CategoryRead)
def update_category(category_id: int, body: CategoryUpdate, session: SessionDep) -> Category:
    """Update a category's name."""
    category = session.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found.")
    category.name = body.name
    session.add(category)
    session.commit()
    session.refresh(category)
    return category


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int, session: SessionDep) -> None:
    """Delete a category. Books in this category will become uncategorized."""
    category = session.get(Category, category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Category not found.")
    session.delete(category)
    session.commit()
