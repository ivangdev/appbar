"""Schemas de autenticacion."""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field


class UserLogin(BaseModel):
    """Credenciales de login."""

    email: EmailStr
    password: str


class ChangePassword(BaseModel):
    """Cambio de password del usuario autenticado."""

    current_password: str
    new_password: str = Field(min_length=8)


class PasswordReset(BaseModel):
    """Restablecimiento sin sesion con codigo de recuperacion de un solo uso."""

    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8)


class Token(BaseModel):
    """Respuesta del login (el token tambien viaja en cookie HttpOnly)."""

    access_token: str
    token_type: str = "bearer"
