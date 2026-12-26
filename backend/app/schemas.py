from typing import Annotated, Literal
from pydantic import BaseModel, EmailStr, Field

Priority = Literal["critical", "high", "medium", "low"]

Status = Literal["open", "escalated", "resolved"]

class Query(BaseModel):
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10, max_length=5000)

class NewTicket(Query):
    customer_name: str = Field(min_length=1, max_length=100)
    customer_email: EmailStr = Field(max_length=200)

class Update(BaseModel):
    status: Status | None = None
    priority: Priority | None = None
    suggested_response: str | None = Field(None, min_length=1, max_length=5000)
    subject: str | None = Field(None, min_length=3, max_length=200)
    description: str | None = Field(None, min_length=10, max_length=5000)
    assignee_id: int | None = None  # 0 removes the assignee
    tags: list[Annotated[str, Field(min_length=1, max_length=30)]] | None = Field(None, max_length=10)

class Note(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

class Bulk(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=100)
    priority: Priority | None = None
    assignee_id: int | None = None
