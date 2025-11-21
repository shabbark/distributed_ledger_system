from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from app.database import get_db, engine, Base
from app.schemas import TransferRequest, TransferResponse, AccountCreate, AccountResponse
from app.services import process_transfer, StaleDataError, InsufficientFundsError, AccountNotFoundError
from app.idempotency import IdempotencyMiddleware
from app.models import Account
import contextlib

@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown

app = FastAPI(lifespan=lifespan)

# Add Idempotency Middleware
app.add_middleware(IdempotencyMiddleware)

@app.post("/accounts", response_model=AccountResponse, status_code=status.HTTP_201_CREATED)
async def create_account(account: AccountCreate, db: AsyncSession = Depends(get_db)):
    new_account = Account(balance=account.initial_balance)
    db.add(new_account)
    await db.commit()
    await db.refresh(new_account)
    return new_account

@app.post("/transfer", response_model=TransferResponse)
async def transfer_funds(request: TransferRequest, db: AsyncSession = Depends(get_db)):
    try:
        async with db.begin(): # Start transaction
            txn = await process_transfer(db, request)
            # Commit happens automatically on exit of async with block if no exception
            
        return TransferResponse(
            transaction_id=txn.id,
            status="success",
            timestamp=txn.timestamp,
            reference_id=txn.reference_id
        )
        
    except StaleDataError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Concurrent modification detected. Please retry."
        )
    except InsufficientFundsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except AccountNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transaction reference ID already exists."
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
