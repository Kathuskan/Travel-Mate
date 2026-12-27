from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.destination import Category


@dataclass(frozen=True)
class CategorySeed:
    name: str
    slug: str


INITIAL_CATEGORIES: tuple[CategorySeed, ...] = (
    CategorySeed(name="Nature & Waterfalls", slug="nature-waterfalls"),
    CategorySeed(name="Beaches", slug="beaches"),
    CategorySeed(name="Historical & Cultural", slug="historical-cultural"),
    CategorySeed(name="Religious Sites", slug="religious-sites"),
    CategorySeed(name="Parks & Recreation", slug="parks-recreation"),
    CategorySeed(name="Adventure", slug="adventure"),
    CategorySeed(name="Restaurants & Cafes", slug="restaurants-cafes"),
    CategorySeed(name="Museums & Galleries", slug="museums-galleries"),
)


def seed_categories(session: Session) -> int:
    """Idempotently insert the 8 initial P0 categories and return count inserted."""
    existing_slugs = set(session.scalars(select(Category.slug)).all())
    inserted = 0

    for item in INITIAL_CATEGORIES:
        if item.slug in existing_slugs:
            continue
        session.add(Category(name=item.name, slug=item.slug))
        inserted += 1

    if inserted > 0:
        session.commit()

    return inserted


def main() -> None:
    with SessionLocal() as session:
        count = seed_categories(session)
        print(f"Seeded {count} new categories (total defined: {len(INITIAL_CATEGORIES)}).")


if __name__ == "__main__":
    main()
