from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from app.core.settings import Settings
from fastapi import FastAPI
from support import (
    Account,
    AccountFactory,
    build_settings,
    create_account,
    make_client,
    running_app,
)


@pytest.fixture
def settings() -> Settings:
    return build_settings()


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    async with running_app(settings) as application:
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    async with make_client(app) as http_client:
        yield http_client


@pytest.fixture
async def account_factory(app: FastAPI) -> AsyncIterator[AccountFactory]:
    clients: list[httpx.AsyncClient] = []

    async def factory(**kwargs: Any) -> Account:
        account = await create_account(app, **kwargs)
        clients.append(account.client)
        return account

    yield factory
    for account_client in clients:
        await account_client.aclose()
