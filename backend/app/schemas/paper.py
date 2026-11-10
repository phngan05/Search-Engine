from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Paper(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=200, pattern=r"^[\w.\-/]+$")
    title: str = Field(min_length=1)
    category: str = Field(min_length=1)
    category_code: list[Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9-]*(?:\.[A-Za-z][A-Za-z0-9-]*)?$")]] = Field(min_length=1)
    published_date: date
    updated_date: date
    authors: str = Field(min_length=1)
    first_author: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    summary_word_count: int = Field(ge=1)

    @model_validator(mode="after")
    def consistent_dates(self):
        if self.updated_date < self.published_date:
            raise ValueError("updated_date must be on or after published_date")
        if self.summary_word_count != len(self.summary.split()):
            raise ValueError("summary_word_count does not match summary")
        return self


class SearchHit(Paper):
    score: float | None = None
    highlights: dict[str, list[str]] = Field(default_factory=dict)


class SearchResponse(BaseModel):
    total: int
    page: int
    size: int
    took_ms: float
    engine_took_ms: float
    mode: Literal["elasticsearch", "demo"]
    items: list[SearchHit]


class Category(BaseModel):
    code: str
    name: str
    count: int


class CategoriesResponse(BaseModel):
    items: list[Category]
    total_papers: int
    mode: Literal["elasticsearch", "demo"]


class SuggestionsResponse(BaseModel):
    items: list[str]
