"""
REST API for the enhanced blockchain system.
Provides endpoints for wallet management, transactions, and blockchain operations.
"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import logging
from typing import Dict, List, Optional, Any, Union
from contextlib import asynccontextmanager

from crypto import generate_wallet
from blockchain import BlockchainService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global blockchain service instance
blockchain_service: Optional[BlockchainService] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    global blockchain_service
    blockchain_service = BlockchainService()
    await blockchain_service.initialize()
    logger.info("Blockchain API started")
    yield
    # Shutdown
    if blockchain_service:
        await blockchain_service.stop_mining()
        logger.info("Blockchain API shutdown")


app = FastAPI(
    title="Enhanced Blockchain API",
    description="High-performance blockchain with UTXO model and async operations",
    version="3.0.0",
    lifespan=lifespan
)


# Wallet Management Endpoints
@app.post("/wallet/create")
async def create_wallet(name: str) -> Dict[str, str]:
    """Create a new wallet."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    wallet = generate_wallet()
    return {
        "name": name,
        "address": wallet.address,
        "public_key": wallet.public_key,
        "private_key": wallet.private_key
    }


@app.get("/wallet/balance/{address}")
async def get_balance(address: str) -> Dict[str, Union[str, float]]:
    """Get wallet balance."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    balance = await blockchain_service.get_balance(address)
    return {
        "address": address,
        "balance": balance
    }


# Transaction Endpoints
@app.post("/transaction")
async def create_transaction(
    sender: str,
    receiver: str,
    amount: float,
    private_key: str,
    fee: float = 0.1
) -> Dict[str, Union[str, Dict[str, Any]]]:
    """Create a new transaction."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    try:
        transaction = await blockchain_service.create_transaction(
            sender=sender,
            receiver=receiver,
            amount=amount,
            private_key=private_key,
            fee=fee
        )
        return {
            "message": "Transaction created successfully",
            "transaction_id": transaction["txid"],
            "transaction": transaction
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/transaction/{txid}")
async def get_transaction(txid: str) -> Dict[str, Any]:
    """Get transaction by ID."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    transaction = await blockchain_service.get_transaction(txid)
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    return transaction


@app.get("/mempool")
async def get_mempool() -> Dict[str, Union[int, List[Dict[str, Any]]]]:
    """Get all transactions in mempool."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    mempool = await blockchain_service.db.get_mempool_transactions()
    return {
        "mempool_size": len(mempool),
        "transactions": mempool
    }


# Mining Endpoints
@app.post("/mine/{miner_address}")
async def mine_block(miner_address: str) -> Dict[str, Union[str, int, float]]:
    """Mine a single block."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    try:
        result = await blockchain_service.mine_block(miner_address)
        return {
            "message": "Block mined successfully",
            "block_hash": result.hash,
            "block_index": result.block["index"],
            "nonce": result.nonce,
            "duration": result.duration,
            "transactions": len(result.block["transactions"])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/mine/start/{miner_address}")
async def start_mining(miner_address: str) -> Dict[str, str]:
    """Start continuous mining."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    try:
        task = await blockchain_service.start_mining(miner_address)
        return {
            "message": "Mining started successfully",
            "miner_address": miner_address
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/mine/stop")
async def stop_mining() -> Dict[str, str]:
    """Stop mining."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    await blockchain_service.stop_mining()
    return {"message": "Mining stopped"}


# Blockchain Information Endpoints
@app.get("/block/{block_hash}")
async def get_block(block_hash: str) -> Dict[str, Any]:
    """Get block by hash."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    block = await blockchain_service.get_block(block_hash)
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    
    return block


@app.get("/chain/length")
async def get_chain_length() -> Dict[str, int]:
    """Get current chain length."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    length = await blockchain_service.get_chain_length()
    return {"chain_length": length}


@app.get("/stats")
async def get_stats() -> Dict[str, Any]:
    """Get blockchain statistics."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    stats = await blockchain_service.get_stats()
    return stats


@app.get("/health")
async def health_check() -> Dict[str, str]:
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "blockchain_v3",
        "version": "3.0.0"
    }


# Utility Endpoints
@app.post("/cleanup/mempool")
async def cleanup_mempool(max_age_hours: int = 24) -> Dict[str, str]:
    """Clean up old mempool transactions."""
    if not blockchain_service:
        raise HTTPException(status_code=500, detail="Blockchain service not initialized")
    
    cleaned = await blockchain_service.cleanup_mempool(max_age_hours)
    return {
        "message": f"Cleaned up {cleaned} old transactions from mempool"
    }


if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8020,
        reload=True,
        log_level="info"
    )
