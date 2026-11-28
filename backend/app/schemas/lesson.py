import uuid
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SectionKind = Literal["introduction", "explanation", "example", "kenyan_example", "activity", "summary"]


class SectionIn(BaseModel):
    kind: SectionKind
    title: str | None = Field(default=None, max_length=200)
    body: str = Field(max_length=20000)

    @field_validator("body")
    @classmethod
    def _body(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("A lesson section cannot be empty.")
        return v

    @field_validator("title")
    @classmethod
    def _title(cls, v: str | None) -> str | None:
        return v.strip() or None if v else None


class LessonCreate(BaseModel):
    sub_strand_id: uuid.UUID
    title: str = Field(min_length=1, max_length=200)
    position: int | None = Field(default=None, ge=0, le=1000)
    origin: Literal["elimuai_authored", "ai_generated"] = "elimuai_authored"
    sections: list[SectionIn] = Field(min_length=1, max_length=20)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("The title cannot be empty.")
        return v


class LessonUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    position: int | None = Field(default=None, ge=0, le=1000)
    sections: list[SectionIn] | None = Field(default=None, min_length=1, max_length=20)

    @model_validator(mode="after")
    def _something_to_change(self) -> "LessonUpdate":
        if not self.model_fields_set:
            raise ValueError("Nothing to update.")
        return self


class LessonReview(BaseModel):
    status: Literal["draft", "in_review", "approved", "rejected"]
    comment: str | None = Field(default=None, max_length=2000)
