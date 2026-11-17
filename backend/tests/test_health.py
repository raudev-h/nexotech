from app.main import app
from tests.helpers import asgi_client


async def test_health():
    async with asgi_client(app) as client:
        r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "funcionando"}
