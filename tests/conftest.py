import pytest
import asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.database import Base, get_db
from app.main import app
from app.config import settings

# Use a separate test database or the same one (for simplicity in this demo, we use the same but ideally should be different)
# In a real scenario, we'd override settings.DATABASE_URL

@pytest.fixture
async def engine_fixture():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest.fixture
async def client(engine_fixture):
    async with AsyncClient(app=app, base_url="http://test") as c:
        yield c
