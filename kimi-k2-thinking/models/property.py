"""
Data models for property listings
"""

from dataclasses import dataclass, asdict
from typing import List, Optional
from datetime import datetime


@dataclass
class PropertyImage:
    url: str
    filename: str
    downloaded: bool = False


@dataclass
class PropertyListing:
    id: str
    title: str
    url: str
    price: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    images: Optional[List[PropertyImage]] = None
    land_size: Optional[str] = None
    building_size: Optional[str] = None
    score: float = 0.0
    match_reasoning: str = ""
    processed_at: Optional[str] = None

    def __post_init__(self):
        if self.images is None:
            self.images = []
        if self.processed_at is None:
            self.processed_at = datetime.now().isoformat()

    def to_dict(self):
        data = asdict(self)
        return data

    def get_folder_name(self):
        safe_title = "".join(
            c for c in self.title if c.isalnum() or c in (" ", "-", "_")
        ).rstrip()
        return f"{self.id}-{safe_title[:50]}"


@dataclass
class SearchCriteria:
    location: str
    radius_km: int
    price_min: int
    price_max: int
    land_min_m2: int
    keywords: List[str]
    excluded_keywords: List[str]
    categories: List[str]

    @classmethod
    def from_config(cls, config_data: dict):
        return cls(
            location=config_data.get("location", "Warsaw"),
            radius_km=config_data.get("radius_km", 50),
            price_min=config_data.get("price_min", 300000),
            price_max=config_data.get("price_max", 3000000),
            land_min_m2=config_data.get("land_min_m2", 1000),
            keywords=config_data.get("keywords", []),
            excluded_keywords=config_data.get("excluded_keywords", []),
            categories=config_data.get("categories", ["houses", "plots"]),
        )
