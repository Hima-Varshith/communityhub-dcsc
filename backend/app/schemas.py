from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class LoginRequest(BaseModel):
    email: str
    password: str


class ListingCreate(BaseModel):
    category: Literal["ITEM", "SERVICE", "ACTIVITY"]
    title: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1)
    location: str | None = Field(default=None, max_length=120)
    capacity: int = Field(gt=0)
    offer_mode: Literal["SALE", "SHARE", "DONATE"] | None = None
    price_cents: int | None = Field(default=None, ge=0)
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def category_fields(self) -> "ListingCreate":
        self.title = self.title.strip()
        self.description = self.description.strip()
        self.location = self.location.strip() if self.location is not None else None
        if self.location == "":
            self.location = None
        if not self.title or not self.description:
            raise ValueError("Title and description cannot be blank.")
        if self.category == "ITEM":
            if self.offer_mode is None or self.starts_at is not None or self.ends_at is not None:
                raise ValueError("Items need an offer mode and no time slot.")
        else:
            if self.offer_mode is not None or self.starts_at is None or self.ends_at is None:
                raise ValueError("Services and activities need a time range and no offer mode.")
            if (
                self.starts_at.utcoffset() is None
                or self.ends_at.utcoffset() is None
                or self.starts_at >= self.ends_at
            ):
                raise ValueError("Use timezone-aware times with starts_at before ends_at.")
        return self
