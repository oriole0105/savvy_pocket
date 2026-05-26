from sqlalchemy.orm import Session
from ..models import Category
from ..schemas import CategoryCreate, CategoryOut


def _full_path(cat: Category) -> str:
    if cat.parent:
        return f"{cat.parent.name}/{cat.name}"
    return cat.name


def get_all(db: Session) -> list[CategoryOut]:
    roots = db.query(Category).filter(Category.parent_id.is_(None), Category.archived_at.is_(None)).all()
    return [_to_out(c) for c in roots]


def get_or_create_by_path(db: Session, path: str, kind: str) -> Category:
    """解析 '父/子' 格式；不存在就自動建立。"""
    parts = [p.strip() for p in path.split("/", 1)]
    if len(parts) == 1:
        return _get_or_create(db, parts[0], kind, parent_id=None)
    parent = _get_or_create(db, parts[0], kind, parent_id=None)
    return _get_or_create(db, parts[1], kind, parent_id=parent.id)


def _get_or_create(db: Session, name: str, kind: str, parent_id: int | None) -> Category:
    cat = (
        db.query(Category)
        .filter(Category.name == name, Category.kind == kind, Category.parent_id == parent_id)
        .first()
    )
    if cat:
        return cat
    cat = Category(name=name, kind=kind, parent_id=parent_id)
    db.add(cat)
    db.flush()  # get id without commit
    return cat


def create(db: Session, data: CategoryCreate) -> CategoryOut:
    cat = _get_or_create(db, data.name, data.kind, data.parent_id)
    db.commit()
    return _to_out(cat)


def _to_out(cat: Category) -> CategoryOut:
    return CategoryOut(
        id=cat.id,
        name=cat.name,
        kind=cat.kind,
        parent_id=cat.parent_id,
        full_path=_full_path(cat),
        children=[_to_out(c) for c in cat.children if not c.archived_at],
    )


def full_path(cat: Category) -> str:
    return _full_path(cat)
