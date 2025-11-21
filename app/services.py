from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_
from app.models import Account, Transaction, LedgerEntry, EntryDirection
from app.schemas import TransferRequest
import uuid

class StaleDataError(Exception):
    """Raised when optimistic locking fails due to concurrent updates."""
    pass

class InsufficientFundsError(Exception):
    pass

class AccountNotFoundError(Exception):
    pass

async def process_transfer(session: AsyncSession, transfer_data: TransferRequest):
    # We use the session passed in, which should be in a transaction context if managed externally,
    # or we manage it here. The prompt says "Use a single DB transaction".
    # We'll assume the caller handles the commit/rollback or we do it here.
    # Best practice: Service functions should run within a transaction provided by the caller or context.
    # However, to ensure atomicity of the whole operation, we'll assume `session` is active.
    
    # 1. Fetch both accounts
    stmt = select(Account).where(Account.id.in_([transfer_data.from_account_id, transfer_data.to_account_id]))
    result = await session.execute(stmt)
    accounts = result.scalars().all()
    
    account_map = {acc.id: acc for acc in accounts}
    
    if transfer_data.from_account_id not in account_map or transfer_data.to_account_id not in account_map:
        raise AccountNotFoundError("One or both accounts not found")
        
    sender = account_map[transfer_data.from_account_id]
    receiver = account_map[transfer_data.to_account_id]
    
    # Check balance (optional but good practice)
    if sender.balance < transfer_data.amount:
        raise InsufficientFundsError("Insufficient funds")

    # 2. Optimistic Locking Updates
    # Update Sender
    stmt_sender = (
        update(Account)
        .where(
            and_(
                Account.id == sender.id,
                Account.version == sender.version
            )
        )
        .values(
            balance=sender.balance - transfer_data.amount,
            version=sender.version + 1
        )
    )
    result_sender = await session.execute(stmt_sender)
    
    if result_sender.rowcount == 0:
        raise StaleDataError("Concurrent update detected on sender account")

    # Update Receiver
    stmt_receiver = (
        update(Account)
        .where(
            and_(
                Account.id == receiver.id,
                Account.version == receiver.version
            )
        )
        .values(
            balance=receiver.balance + transfer_data.amount,
            version=receiver.version + 1
        )
    )
    result_receiver = await session.execute(stmt_receiver)
    
    if result_receiver.rowcount == 0:
        # Note: If sender update succeeded but receiver failed, we must rollback.
        # The session transaction will handle this if we raise an exception.
        raise StaleDataError("Concurrent update detected on receiver account")

    # 3. Create Transaction Record
    new_txn = Transaction(
        reference_id=transfer_data.reference_id,
        metadata_info=transfer_data.metadata
    )
    session.add(new_txn)
    await session.flush() # Flush to get the ID

    # 4. Create Ledger Entries
    debit_entry = LedgerEntry(
        transaction_id=new_txn.id,
        account_id=sender.id,
        direction=EntryDirection.DEBIT,
        amount=transfer_data.amount
    )
    credit_entry = LedgerEntry(
        transaction_id=new_txn.id,
        account_id=receiver.id,
        direction=EntryDirection.CREDIT,
        amount=transfer_data.amount
    )
    
    session.add(debit_entry)
    session.add(credit_entry)
    
    # We don't commit here, we let the caller (API route) commit.
    return new_txn
