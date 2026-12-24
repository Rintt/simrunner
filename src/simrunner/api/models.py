"""The API contract: request and response models, validated by Pydantic and shown in /docs."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import Path
from pydantic import BaseModel, ConfigDict, Field, field_validator

from simrunner.calculations import Stat
from simrunner.config import settings

NAME_PATTERN = r"^[A-Za-z0-9_-]+$"  # names go into blob paths, so this blocks "..", "/", etc.

Attribute = Literal["pressure", "velocity"]
UserId = Annotated[str, Path(pattern=NAME_PATTERN, description="user id, e.g. 0")]
Simulation = Annotated[str, Path(pattern=NAME_PATTERN, description="simulation name, e.g. dambreak")]


class StatsQuery(BaseModel):
    """Query parameters of /stats. Lists accept outputs=0,1,2 as well as outputs=0&outputs=1."""

    model_config = ConfigDict(extra="forbid")  # a misspelled parameter is an error, not silently ignored

    attribute: Attribute
    stat: Stat
    outputs: list[Annotated[int, Field(ge=0)]] = Field(
        min_length=1, max_length=settings.max_outputs, description="output numbers, e.g. 0,1,2"
    )
    parts: list[str] = Field(
        min_length=1, max_length=settings.max_parts, description="part names, e.g. housing,obstacle"
    )

    @field_validator("outputs", "parts", mode="before")
    @classmethod
    def split_commas(cls, value: object) -> list[str]:
        values = value if isinstance(value, list) else [value]
        return [item.strip() for v in values for item in str(v).split(",") if item.strip()]

    @field_validator("outputs")
    @classmethod
    def unique_outputs(cls, value: list[int]) -> list[int]:
        return sorted(set(value))  # duplicates would count the same particles twice

    @field_validator("parts")
    @classmethod
    def unique_parts(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(value))  # drop duplicates, keep the client's order


class StatsResponse(BaseModel):
    user_id: str
    simulation: str
    attribute: Attribute
    stat: Stat
    outputs: list[int]
    parts: list[str]
    count: int = Field(description="number of particle values the statistic was computed over")
    value: float


class Health(BaseModel):
    status: Literal["ok"]


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # allows building it from a Job object

    id: uuid.UUID
    simulation_id: int
    status: str
    parameters: dict[str, Any]
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")  # a misspelled field is an error, not silently ignored

    simulation_id: int
    parameters: dict[str, Any] = Field(default_factory=dict, examples=[{"resolution": 0.01, "end_time": 2.5}])
