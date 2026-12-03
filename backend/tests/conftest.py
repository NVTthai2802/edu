import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.rate_limit import close_redis
from app.db.seed import seed_phase0, seed_phase1, seed_phase2, seed_phase3
from app.db.session import close_engine, get_session_factory
from app.main import app


@pytest_asyncio.fixture(scope="session", autouse=True)
async def seed_database_once():
    factory = get_session_factory()
    async with factory() as session:
        ctx0 = await seed_phase0(session)
        await seed_phase1(session, ctx0)
        await seed_phase2(session, ctx0)
        await seed_phase3(session, ctx0)
    yield
    await close_redis()
    await close_engine()


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac


async def login_as(client: AsyncClient, identifier: str, password: str) -> str:
    resp = await client.post("/api/v1/auth/login", json={"identifier": identifier, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]
