import pytest
import asyncio
import uuid
from app.models import Account

@pytest.mark.asyncio
async def test_create_account(client):
    response = await client.post("/accounts", json={"initial_balance": 1000})
    assert response.status_code == 201
    data = response.json()
    assert data["balance"] == 1000
    return data["id"]

@pytest.mark.asyncio
async def test_transfer_success(client):
    # Setup
    sender_id = await test_create_account(client)
    receiver_id = await test_create_account(client)
    
    payload = {
        "from_account_id": sender_id,
        "to_account_id": receiver_id,
        "amount": 100,
        "reference_id": f"ref-{uuid.uuid4()}"
    }
    
    response = await client.post("/transfer", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"

@pytest.mark.asyncio
async def test_idempotency(client):
    sender_id = await test_create_account(client)
    receiver_id = await test_create_account(client)
    ref_id = f"ref-{uuid.uuid4()}"
    
    payload = {
        "from_account_id": sender_id,
        "to_account_id": receiver_id,
        "amount": 100,
        "reference_id": ref_id
    }
    headers = {"Idempotency-Key": ref_id}
    
    # First Request
    response1 = await client.post("/transfer", json=payload, headers=headers)
    assert response1.status_code == 200
    
    # Second Request (Replay)
    response2 = await client.post("/transfer", json=payload, headers=headers)
    assert response2.status_code == 200
    assert response2.json() == response1.json() # Should be identical cached response

@pytest.mark.asyncio
async def test_concurrency(client):
    sender_id = await test_create_account(client)
    receiver_id = await test_create_account(client)
    
    # We want to make 2 concurrent transfers from the same sender
    # This should trigger optimistic locking if they try to update the same version
    
    async def make_transfer(amount, ref_suffix):
        payload = {
            "from_account_id": sender_id,
            "to_account_id": receiver_id,
            "amount": amount,
            "reference_id": f"concurrent-{ref_suffix}"
        }
        return await client.post("/transfer", json=payload)

    # Run 5 concurrent requests
    tasks = [make_transfer(10, i) for i in range(5)]
    responses = await asyncio.gather(*tasks)
    
    success_count = sum(1 for r in responses if r.status_code == 200)
    conflict_count = sum(1 for r in responses if r.status_code == 409)
    
    # At least one should succeed, others might fail due to version conflict
    assert success_count >= 1
    # In a high contention scenario, we expect conflicts
    print(f"Success: {success_count}, Conflicts: {conflict_count}")
