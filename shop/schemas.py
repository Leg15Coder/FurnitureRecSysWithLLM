from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    name: str = Field(..., min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class CartAddIn(BaseModel):
    item_id: str
    quantity: int = Field(1, ge=1, le=99)


class CartUpdateIn(BaseModel):
    quantity: int = Field(..., ge=0, le=99)


class OrderIn(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field("", max_length=40)
    address: str = Field("", max_length=300)
    comment: str = Field("", max_length=500)
    payment_method: str = Field("card", pattern="^(card|cash)$")
    delivery_method: str = Field("courier", pattern="^(courier|pickup)$")


class PromoIn(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    subtitle: str = ""
    text: str = ""
    image: str = ""
    category: str = ""
    discount_percent: int = Field(0, ge=0, le=100)
    active: bool = True
    sort_order: int = 0


class RecommendIn(BaseModel):
    query: str = Field("", max_length=500)
    top_k: int = Field(8, ge=1, le=20)
