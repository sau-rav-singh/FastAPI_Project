from datetime import datetime
from enum import StrEnum
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


class UserRole(StrEnum):
    ADMIN = "admin"
    CUSTOMER = "customer"


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=3000)
    category: str = Field(min_length=1, max_length=80)
    price: int = Field(ge=50, description="Price in the smallest currency unit (paise)")
    stock: int = Field(ge=0, le=100000)
    image_url: str = Field(default="", max_length=1000)
    active: bool = True

    @field_validator("name", "category")
    @classmethod
    def values_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("image_url")
    @classmethod
    def image_url_must_be_http(cls, value: str) -> str:
        value = value.strip()
        if value and urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("Image URL must use HTTP or HTTPS")
        return value


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=3000)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    price: int | None = Field(default=None, ge=50)
    stock: int | None = Field(default=None, ge=0, le=100000)
    image_url: str | None = Field(default=None, max_length=1000)
    active: bool | None = None

    @field_validator("name", "category")
    @classmethod
    def values_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("This field cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("image_url")
    @classmethod
    def image_url_must_be_http(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Image URL cannot be null")
        value = value.strip()
        if value and urlparse(value).scheme not in {"http", "https"}:
            raise ValueError("Image URL must use HTTP or HTTPS")
        return value

    @field_validator("description", "price", "stock", "active", mode="before")
    @classmethod
    def fields_cannot_be_null(cls, value):
        if value is None:
            raise ValueError("This field cannot be null")
        return value


class ProductResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    price: int
    stock: int
    image_url: str
    active: bool


class ProductPage(BaseModel):
    items: list[ProductResponse]
    page: int
    page_size: int
    total: int
    total_pages: int


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if "@" not in value or value.startswith("@") or value.endswith("@"):
            raise ValueError("Enter a valid email address")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: UserRole


class UserResponse(BaseModel):
    email: str
    role: UserRole


class CartItemRequest(BaseModel):
    product_id: str
    quantity: int = Field(ge=1, le=99)


class CartLine(BaseModel):
    product: ProductResponse
    quantity: int
    line_total: int


class CartResponse(BaseModel):
    items: list[CartLine]
    total: int


class OrderLine(BaseModel):
    product_id: str
    name: str
    quantity: int
    unit_price: int
    line_total: int


class OrderStatus(StrEnum):
    PENDING_PAYMENT = "pending_payment"
    PROCESSING = "processing"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class PaymentStatus(StrEnum):
    UNPAID = "unpaid"
    PAID = "paid"
    REFUNDED = "refunded"


class PaymentMethod(StrEnum):
    COD = "cod"
    STRIPE = "stripe"


class ShippingAddress(BaseModel):
    name: str
    line1: str
    line2: str | None
    city: str | None
    state: str | None
    postal_code: str | None
    country: str


class ShippingAddressInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    line1: str = Field(min_length=1, max_length=200)
    line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=3, max_length=16)
    country: str = Field(default="IN", pattern=r"^[A-Z]{2}$")

    @field_validator("name", "line1", "city", "state", "postal_code")
    @classmethod
    def values_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank")
        return value

    @field_validator("line2")
    @classmethod
    def normalize_line2(cls, value: str | None) -> str | None:
        return value.strip() if value else None


class CheckoutRequest(BaseModel):
    shipping_address: ShippingAddressInput | None = None


class OrderResponse(BaseModel):
    id: str
    items: list[OrderLine]
    total: int
    status: OrderStatus
    payment_status: PaymentStatus
    payment_method: PaymentMethod
    checkout_url: str | None
    shipping_address: ShippingAddress | None = None
    created_at: datetime


class OrderPage(BaseModel):
    items: list[OrderResponse]
    page: int
    page_size: int
    total: int
    total_pages: int


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class CheckoutResponse(BaseModel):
    order: OrderResponse
    checkout_url: str | None = None
