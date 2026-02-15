from typing import Optional
from uuid import UUID
from pydantic import BaseModel
from datetime import datetime
from server.app.models import OrderStatus


class Token(BaseModel):
    """Represents an authentication token."""

    access_token: str
    token_type: str


class TokenData(BaseModel):
    """Holds optional username data for authentication tokens."""

    username: Optional[str] = None


class UserBase(BaseModel):
    """Represents a base user model with username and optional disabled status."""

    username: str
    disabled: Optional[bool] = None


class UserInDB(UserBase):
    """Represents a user in the database, including a hashed password."""

    hashed_password: str


class User(UserBase):
    """Represents a user with a unique identifier."""

    id: UUID


class CustomerBase(BaseModel):
    """Represents basic customer information."""

    name: str
    address: str
    username: Optional[str] = None


class CustomerCreate(CustomerBase):
    """Represents customer creation data, including a hash for security purposes."""

    hash: str


class CustomerRead(CustomerBase):
    """Represents customer data retrieved from the database."""

    id: UUID
    disabled: Optional[bool] = None

    class Config:
        orm_mode = True


class ProductBase(BaseModel):
    """Represents a product with basic details like name, price, and stock quantity."""

    name: str
    price: float
    quantity_in_stock: int


class ProductCreate(ProductBase):
    """Represents data required to create a new product."""

    pass


class ProductRead(ProductBase):
    """Represents product data retrieved from the database."""

    id: UUID

    class Config:
        orm_mode = True


class OrderBase(BaseModel):
    """Represents an order with a product ID and quantity."""

    product_id: UUID
    quantity: int = 1


class OrderCreate(OrderBase):
    """Represents data required to create a new order."""

    pass


class OrderRead(OrderBase):
    """Represents order data retrieved from the database, including customer and product details."""

    id: UUID
    customer_id: UUID
    status: OrderStatus
    order_date: datetime
    product: ProductRead

    class Config:
        orm_mode = True
