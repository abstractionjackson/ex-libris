"""Tag routes: /tags"""

from fastapi import APIRouter, HTTPException
from sqlmodel import select

from ex_libris.api.deps import SessionDep
from ex_libris.api.schemas import TagCreate, TagRead
from ex_libris.models import Tag

router = APIRouter()


@router.get("", response_model=list[TagRead])
def list_tags(session: SessionDep) -> list[Tag]:
    """Return all tags ordered by name."""
    return list(session.exec(select(Tag).order_by(Tag.name)).all())


@router.post("", response_model=TagRead, status_code=201)
def create_tag(body: TagCreate, session: SessionDep) -> Tag:
    """Create a new tag."""
    tag = Tag(name=body.name.strip())
    session.add(tag)
    session.commit()
    session.refresh(tag)
    return tag


@router.delete("/{tag_id}", status_code=204)
def delete_tag(tag_id: int, session: SessionDep) -> None:
    """Delete a tag (removed from all associated books)."""
    tag = session.get(Tag, tag_id)
    if not tag:
        raise HTTPException(status_code=404, detail="Tag not found.")
    session.delete(tag)
    session.commit()
