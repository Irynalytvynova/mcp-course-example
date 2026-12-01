import os
from functools import lru_cache
from typing import Any

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, EmailStr, Field, field_validator

load_dotenv()

BASE_URL = os.getenv("QAUTO_BASE_URL", "https://qauto.forstudy.space/api").rstrip("/")

mcp = FastMCP("qauto-mcp")


@lru_cache
def get_client() -> httpx.AsyncClient:
    """Повертає один спільний HTTP-клієнт на процес MCP-сервера для збереження cookie sid."""
    return httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=30.0,
        headers={"Content-Type": "application/json"},
        verify=False,
    )


class SignUpInput(BaseModel):
    name: str = Field(min_length=2, max_length=20)
    last_name: str = Field(min_length=2, max_length=20, alias="lastName")
    email: EmailStr
    password: str = Field(min_length=8, max_length=15)
    repeat_password: str = Field(alias="repeatPassword")

    model_config = {"populate_by_name": True}

    @field_validator("password")
    @classmethod
    def password_rules(cls, v: str) -> str:
        if not (any(c.isupper() for c in v) and any(c.islower() for c in v) and any(c.isdigit() for c in v)):
            raise ValueError("password must contain upper, lower and digit")
        return v

    @field_validator("repeat_password")
    @classmethod
    def passwords_match(cls, v: str, info):
        if "password" in info.data and v != info.data["password"]:
            raise ValueError("passwords must match")
        return v


class SignInInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=15)


async def _api_json(response: httpx.Response) -> dict[str, Any]:
    response.raise_for_status()
    return response.json()


@mcp.tool()
async def signup(
    name: str,
    lastName: str,
    email: str,
    password: str,
    repeatPassword: str,
) -> dict[str, Any]:
    """Зареєструвати користувача в qauto і зберегти сесію для наступних tools."""
    payload = SignUpInput(
        name=name,
        lastName=lastName,
        email=email,
        password=password,
        repeatPassword=repeatPassword,
    ).model_dump(by_alias=True)
    r = await get_client().post("/auth/signup", json=payload)
    return await _api_json(r)


@mcp.tool()
async def signin(
    email: str | None = None,
    password: str | None = None,
) -> dict[str, Any]:
    """Увійти в існуючий акаунт qauto і зберегти сесію для наступних tools."""
    resolved_email = email or os.getenv("QAUTO_EMAIL", "")
    resolved_password = password or os.getenv("QAUTO_PASSWORD", "")
    payload = SignInInput(email=resolved_email, password=resolved_password).model_dump()
    r = await get_client().post("/auth/signin", json=payload)
    return await _api_json(r)


@mcp.tool()
async def add_car(carBrandId: int, carModelId: int, mileage: int) -> dict[str, Any]:
    """Додати авто в гараж поточного користувача."""
    payload = {
        "carBrandId": carBrandId,
        "carModelId": carModelId,
        "mileage": mileage,
    }
    r = await get_client().post("/cars", json=payload)
    return await _api_json(r)


@mcp.tool()
async def get_cars() -> dict[str, Any]:
    """Отримати список усіх авто поточного користувача."""
    r = await get_client().get("/cars")
    return await _api_json(r)


if __name__ == "__main__":
    mcp.run(transport="stdio")
