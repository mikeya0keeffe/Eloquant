from typing import Optional
from uuid import UUID
from pydantic import BaseModel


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
