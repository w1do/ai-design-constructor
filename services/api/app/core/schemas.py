from pydantic import BaseModel, Field


class DataResponse[ItemT](BaseModel):
    data: ItemT = Field(description="Данные ответа")


class ListResponse[ItemT](BaseModel):
    data: list[ItemT] = Field(description="Элементы страницы")
    next_cursor: str | None = Field(default=None, description="Курсор следующей страницы")
