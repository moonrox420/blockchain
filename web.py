"""
Web interface for the crypto miner.
Provides a dashboard to monitor mining statistics and control the miner.
"""
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
import asyncio
from typing import Dict, Any
from blockchain import BlockchainService
from crypto import generate_wallet
from models_v2 import Wallet


app = FastAPI(title="Crypto Miner Dashboard", description="Monitor and control your crypto miner")
templates = Jinja2Templates(directory="templates")

# Global miner instance (in production, use dependency injection)
miner = None


class WebMiner:
    """Web interface wrapper for the miner."""
    
    def __init__(self, blockchain: BlockchainService, wallet: Wallet):
        self.blockchain = blockchain
        self.wallet = wallet
    
    async def get_dashboard_data(self):
        """Get data for the dashboard."""
        stats = await self.blockchain.get_stats()
        balance = await self.blockchain.get_balance(self.wallet.address)
        
        return {
            "stats": stats,
            "balance": balance,
            "wallet_address": self.wallet.address,
            "mining_active": stats.get("mining_active", False)
        }


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Main dashboard page."""
    if miner is None:
        return HTMLResponse("<h1>Miner not initialized</h1>")
    
    data = await miner.get_dashboard_data()
    return templates.TemplateResponse("dashboard.html", {"request": request, **data})


@app.get("/api/stats")
async def get_stats():
    """API endpoint for mining statistics."""
    if miner is None:
        return {"error": "Miner not initialized"}
    
    return await miner.get_dashboard_data()


@app.post("/api/mine")
async def mine_block():
    """API endpoint to mine a single block."""
    if miner is None:
        return {"error": "Miner not initialized"}
    
    try:
        block = await miner.blockchain.mine_block(miner.wallet.address)
        return {"success": True, "block_hash": block.hash, "nonce": block.nonce}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/start")
async def start_mining():
    """Start continuous mining."""
    if miner is None:
        return {"error": "Miner not initialized"}
    
    try:
        await miner.blockchain.start_mining(miner.wallet.address)
        return {"success": True}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/stop")
async def stop_mining():
    """Stop continuous mining."""
    if miner is None:
        return {"error": "Miner not initialized"}
    
    try:
        await miner.blockchain.stop_mining()
        return {"success": True}
    except Exception as e:
        return {"error": str(e)}


async def start_web_server(blockchain: BlockchainService, wallet, host: str = "127.0.0.1", port: int = 8000):
    """Start the web server."""
    global miner
    miner = WebMiner(blockchain, wallet)
    
    config = uvicorn.Config(app, host=host, port=port, log_level="info")
    server = uvicorn.Server(config)
    
    await server.serve()


if __name__ == "__main__":
    # For testing the web server standalone
    import asyncio
    
    async def test():
        blockchain = BlockchainService("blockchain_v3.db", 4)
        wallet = generate_wallet()
        await blockchain.initialize()
        
        await start_web_server(blockchain, wallet)
    
    asyncio.run(test())