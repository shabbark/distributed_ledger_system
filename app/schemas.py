from pydantic import BaseModel, Field, UUID4
from decimal import Decimal
from typing import Optional, Dict, Any
from datetime import datetime

class TransferRequest(BaseModel):
    from_account_id: UUID4
    to_account_id: UUID4
    amount: Decimal = Field(..., gt=0, description="Amount to transfer, must be positive")
    reference_id: str = Field(..., min_length=1, description="Unique reference ID for idempotency")
    metadata: Optional[Dict[str, Any]] = None

class TransferResponse(BaseModel):
    transaction_id: UUID4
    status: str = "success"
    timestamp: datetime
    reference_id: str

class AccountCreate(BaseModel):
    initial_balance: Decimal = Field(default=0, ge=0)

class AccountResponse(BaseModel):
    id: UUID4
    balance: Decimal
    version: int
