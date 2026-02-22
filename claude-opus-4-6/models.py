"""Data classes for otodom property search results."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass
class ListingSummary:
    """Summary of a listing as seen on the search results page."""

    id: str
    title: str
    slug: str
    url: str
    price: float | None = None
    currency: str = "PLN"
    area: float | None = None
    terrain_area: float | None = None
    location: str = ""
    thumbnail_url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ListingDetails:
    """Full details of a listing from its detail page."""

    id: str
    title: str
    url: str
    description: str = ""
    price: float | None = None
    currency: str = "PLN"
    area: float | None = None
    terrain_area: float | None = None
    location: str = ""
    location_coordinates: dict[str, float] = field(default_factory=dict)
    characteristics: dict[str, Any] = field(default_factory=dict)
    features: list[str] = field(default_factory=list)
    image_urls: list[str] = field(default_factory=list)
    owner_type: str = ""  # "private" or "agency"
    agency_name: str = ""
    date_created: str = ""
    date_modified: str = ""
    raw_target: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Score:
    """Multi-criteria LLM score for a listing."""

    workshop_potential: int = 0
    land_size: int = 0
    transport_access: int = 0
    price_value: int = 0
    existing_buildings: int = 0
    overall: int = 0
    reasoning: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SearchConfig:
    """Configuration for a single search query."""

    type: str  # "dzialka", "dom"
    location: str = "mazowieckie/warszawa/warszawa/warszawa"
    distance_radius: int = 50
    price_min: int | None = None
    price_max: int | None = 500000
    area_min: int | None = None
    area_max: int | None = None
    extra_params: dict[str, str] = field(default_factory=dict)

    def to_otodom_url(self, page: int = 1) -> str:
        """Build the otodom search URL from this config."""
        # Map config type to otodom URL path segment (singular form!)
        # Otodom uses singular: dzialka, dom, mieszkanie (NOT plural)
        type_map = {
            "dzialka": "dzialka",
            "dzialki": "dzialka",
            "dom": "dom",
            "domy": "dom",
            "mieszkanie": "mieszkanie",
            "mieszkania": "mieszkanie",
        }
        estate_path = type_map.get(self.type, self.type)

        base = f"https://www.otodom.pl/pl/wyniki/sprzedaz/{estate_path}/{self.location}"

        params = []
        params.append(f"page={page}")
        params.append("limit=36")
        params.append("viewType=listing")

        if self.distance_radius and self.distance_radius > 0:
            params.append(f"distanceRadius={self.distance_radius}")
        if self.price_min is not None:
            params.append(f"priceMin={self.price_min}")
        if self.price_max is not None:
            params.append(f"priceMax={self.price_max}")
        if self.area_min is not None:
            params.append(f"areaMin={self.area_min}")
        if self.area_max is not None:
            params.append(f"areaMax={self.area_max}")

        for key, value in self.extra_params.items():
            params.append(f"{key}={value}")

        return f"{base}?{'&'.join(params)}"
