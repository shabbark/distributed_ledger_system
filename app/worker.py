from celery import Celery
from celery.schedules import crontab
import asyncio
from sqlalchemy import text
from app.database import AsyncSessionLocal
from app.config import settings
import logging

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

celery_app = Celery(
    "worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND
)

celery_app.conf.beat_schedule = {
    "reconcile-every-60-seconds": {
        "task": "app.worker.reconcile_ledger",
        "schedule": 60.0,
    },
}

@celery_app.task
def reconcile_ledger():
    """
    Background task to verify ledger integrity.
    Runs in a sync wrapper because Celery is sync by default, 
    but we need to call async DB code.
    """
    async def _run_reconciliation():
        logger.info("Starting Ledger Reconciliation...")
        async with AsyncSessionLocal() as session:
            query = text("""
                SELECT transaction_id, 
                       SUM(CASE WHEN direction='CREDIT' THEN amount ELSE -amount END) as net_balance
                FROM ledger_entries 
                GROUP BY transaction_id 
                HAVING SUM(CASE WHEN direction='CREDIT' THEN amount ELSE -amount END) != 0;
            """)
            
            result = await session.execute(query)
            anomalies = result.fetchall()
            
            if anomalies:
                for row in anomalies:
                    logger.critical(f"CRITICAL ALERT: Data Corruption detected for Transaction {row.transaction_id}. Net Balance: {row.net_balance}")
            else:
                logger.info("Reconciliation Complete. No anomalies found.")

    # Run async function in event loop
    loop = asyncio.get_event_loop()
    if loop.is_closed():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    loop.run_until_complete(_run_reconciliation())
