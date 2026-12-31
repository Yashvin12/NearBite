import math
from dataclasses import dataclass

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.db.models import Mess

EARTH_RADIUS_KM = 6371.0088


def haversine_distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)

    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


@dataclass(frozen=True)
class MessDistance:
    mess: Mess
    distance_km: float


class GeoRepository:
    """Database seam for radius queries (PostGIS on PostgreSQL, Haversine on SQLite)."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def _is_postgis_available(self) -> bool:
        bind = self._db.get_bind()
        if bind.dialect.name != "postgresql":
            return False
        result = self._db.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis')")
        ).scalar()
        return bool(result)

    def find_messes_within_radius(
        self,
        *,
        center_lat: float,
        center_lng: float,
        radius_km: float,
        region_id: int | None = None,
    ) -> list[MessDistance]:
        if self._is_postgis_available():
            return self._query_postgis(
                center_lat=center_lat,
                center_lng=center_lng,
                radius_km=radius_km,
                region_id=region_id,
            )
        return self._query_haversine(
            center_lat=center_lat,
            center_lng=center_lng,
            radius_km=radius_km,
            region_id=region_id,
        )

    def _query_haversine(
        self,
        *,
        center_lat: float,
        center_lng: float,
        radius_km: float,
        region_id: int | None,
    ) -> list[MessDistance]:
        stmt = select(Mess)
        if region_id is not None:
            stmt = stmt.where(Mess.region_id == region_id)
        messes = self._db.scalars(stmt).all()
        within: list[MessDistance] = []
        for mess in messes:
            dist = haversine_distance_km(center_lat, center_lng, mess.lat, mess.lng)
            if dist <= radius_km:
                within.append(MessDistance(mess=mess, distance_km=round(dist, 3)))
        within.sort(key=lambda item: item.distance_km)
        return within

    def _query_postgis(
        self,
        *,
        center_lat: float,
        center_lng: float,
        radius_km: float,
        region_id: int | None,
    ) -> list[MessDistance]:
        distance_meters = func.ST_Distance(
            text("ST_SetSRID(ST_MakePoint(messes.lng, messes.lat), 4326)::geography"),
            text("ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography"),
        )
        stmt = (
            select(Mess, distance_meters.label("distance_m"))
            .where(
                func.ST_DWithin(
                    text("ST_SetSRID(ST_MakePoint(messes.lng, messes.lat), 4326)::geography"),
                    text("ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)::geography"),
                    radius_km * 1000.0,
                )
            )
            .params(lat=center_lat, lng=center_lng)
        )
        if region_id is not None:
            stmt = stmt.where(Mess.region_id == region_id)
        stmt = stmt.order_by("distance_m")
        rows = self._db.execute(stmt).all()
        return [
            MessDistance(mess=row[0], distance_km=round(float(row[1]) / 1000.0, 3))
            for row in rows
        ]
