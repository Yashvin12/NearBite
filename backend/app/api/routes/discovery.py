from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_current_user
from app.api.schemas import DiscoveredMessResponse, LocalityResponse
from app.db.models import DietaryPreference, User
from app.db.session import get_db
from app.domain.discovery import DiscoveryEngine, DiscoveryFilters, SortOption

router = APIRouter(prefix="/api", tags=["discovery"])


def _get_discovery_engine(
    request: Request,
    db: Session = Depends(get_db),
) -> DiscoveryEngine:
    return DiscoveryEngine(db=db, cache=request.app.state.cache)


@router.get("/discovery/localities", response_model=list[LocalityResponse])
def list_localities(
    engine: DiscoveryEngine = Depends(_get_discovery_engine),
) -> list[LocalityResponse]:
    return [
        LocalityResponse(name=loc.name, lat=loc.lat, lng=loc.lng)
        for loc in engine.list_localities()
    ]


@router.get("/discovery/compare", response_model=list[DiscoveredMessResponse])
def compare_messes(
    ids: str = Query(..., description="Comma-separated mess slugs or IDs"),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    current_user: User | None = Depends(get_optional_current_user),
    engine: DiscoveryEngine = Depends(_get_discovery_engine),
) -> list[DiscoveredMessResponse]:
    identifiers = [part.strip() for part in ids.split(",") if part.strip()]
    if not identifiers:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provide at least one mess ID or slug to compare",
        )
    if len(identifiers) > 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can compare up to 4 messes at once",
        )
    records = engine.compare(
        identifiers,
        lat=lat,
        lng=lng,
        customer_id=current_user.id if current_user else None,
    )
    return [DiscoveredMessResponse.model_validate(item) for item in records]


@router.get("/discovery", response_model=list[DiscoveredMessResponse])
def discover_messes(
    q: str | None = Query(default=None, max_length=200),
    locality: str | None = Query(default=None, max_length=120),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    category: str | None = Query(default=None, max_length=40),
    dietary: DietaryPreference | None = Query(default=None),
    open_only: bool = Query(default=False),
    radius_km: float | None = Query(default=None, gt=0, le=50),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_items: int | None = Query(default=None, ge=1, le=30),
    sort_by: SortOption = Query(default=SortOption.NEAREST),
    current_user: User | None = Depends(get_optional_current_user),
    engine: DiscoveryEngine = Depends(_get_discovery_engine),
) -> list[DiscoveredMessResponse]:
    filters = DiscoveryFilters(
        q=q,
        locality=locality,
        lat=lat,
        lng=lng,
        category=category,
        dietary=dietary,
        open_only=open_only,
        radius_km=radius_km,
        max_price=max_price,
        min_items=min_items,
        sort_by=sort_by,
        customer_id=current_user.id if current_user else None,
    )
    records = engine.search(filters)
    return [DiscoveredMessResponse.model_validate(item) for item in records]


@router.get("/messes/{mess_identifier}", response_model=DiscoveredMessResponse)
def get_mess_detail(
    mess_identifier: str,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    current_user: User | None = Depends(get_optional_current_user),
    engine: DiscoveryEngine = Depends(_get_discovery_engine),
) -> DiscoveredMessResponse:
    record = engine.get_mess_detail(
        mess_identifier,
        lat=lat,
        lng=lng,
        customer_id=current_user.id if current_user else None,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mess not found",
        )
    return DiscoveredMessResponse.model_validate(record)
