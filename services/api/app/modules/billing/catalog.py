from dataclasses import dataclass


@dataclass(frozen=True)
class PlanSeed:
    code: str
    name: str
    price_minor: int
    currency: str
    max_projects: int
    max_generations_per_month: int
    max_presets: int
    max_members: int
    white_label: bool


PLAN_SEEDS: tuple[PlanSeed, ...] = (
    PlanSeed(
        code="free",
        name="Free",
        price_minor=0,
        currency="RUB",
        max_projects=1,
        max_generations_per_month=10,
        max_presets=3,
        max_members=1,
        white_label=False,
    ),
    PlanSeed(
        code="pro",
        name="Pro",
        price_minor=199000,
        currency="RUB",
        max_projects=5,
        max_generations_per_month=100,
        max_presets=20,
        max_members=5,
        white_label=False,
    ),
    PlanSeed(
        code="studio",
        name="Studio",
        price_minor=499000,
        currency="RUB",
        max_projects=50,
        max_generations_per_month=1000,
        max_presets=100,
        max_members=25,
        white_label=True,
    ),
)
