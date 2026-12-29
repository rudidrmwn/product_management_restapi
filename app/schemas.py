from datetime import datetime
from typing import Annotated

from pydantic import (AfterValidator, AnyUrl, BaseModel, BeforeValidator, ConfigDict,
                      EmailStr, Field, PlainSerializer, StringConstraints, TypeAdapter,
                      field_validator, model_validator)

url_adapter = TypeAdapter(AnyUrl)


def check_url(value: str) -> str:
    url_adapter.validate_python(value)
    return value  # simpan persis seperti input


def blank_to_none(value):
    """Meniru middleware Laravel: trim, lalu string kosong menjadi null."""
    if isinstance(value, str):
        return value.strip() or None
    return value


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Price = Annotated[float, Field(ge=0, le=99999999.99, allow_inf_nan=False)]
Images = Annotated[list[Annotated[str, AfterValidator(check_url)]], Field(min_length=1)]
Description = Annotated[str | None, BeforeValidator(blank_to_none)]
Timestamp = Annotated[datetime | None, PlainSerializer(
    lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.%fZ") if d else None)]


class RegisterIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{'name': 'John Doe', 'email': 'john@example.com', 'password': 'supersecret', 'password_confirmation': 'supersecret'}]})

    name: Name
    email: Annotated[EmailStr, Field(max_length=255)]
    password: str = Field(min_length=8)
    password_confirmation: str | None = None

    @model_validator(mode="after")
    def confirmed(self):
        if self.password != self.password_confirmation:
            raise ValueError("The password field confirmation does not match.")
        return self


class LoginIn(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{'email': 'john@example.com', 'password': 'supersecret'}]})

    email: EmailStr
    password: str = Field(min_length=1)


class ProductCreate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{'title': 'Awesome T-Shirt', 'price': 99.99, 'description': 'Kaos katun', 'category': 'Clothes', 'images': ['https://example.com/image.jpg']}]})

    title: Name
    price: Price
    description: Description = None
    category: Category
    images: Images


class ProductUpdate(BaseModel):
    model_config = ConfigDict(json_schema_extra={"examples": [{'price': 79.5}]})

    title: Name | None = None
    price: Price | None = None
    description: Description = None
    category: Category | None = None
    images: Images | None = None

    @field_validator("title", "price", "category", "images", mode="before")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")
        return value


class RefreshIn(BaseModel):
    refresh_token: str = Field(min_length=1)


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: Timestamp
    updated_at: Timestamp


class UserOut(Out):
    name: str
    email: str
    email_verified_at: Timestamp


class ProductOut(Out):
    title: str
    price: float
    description: str | None
    category: str
    images: list[str] | None
    created_by: str | None
    created_by_id: int | None
    updated_by: str | None
    updated_by_id: int | None
