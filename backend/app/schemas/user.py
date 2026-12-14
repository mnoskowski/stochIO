from pydantic import BaseModel, ConfigDict, EmailStr


class RegisterRequest(BaseModel):
    username: str
    password: str
    email: EmailStr
    display_name: str
    first_name: str | None = None
    last_name: str | None = None


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    display_name: str
    disabled: bool
    first_name: str | None = None
    last_name: str | None = None


class LoginRequest(BaseModel):
    username: str
    password: str
