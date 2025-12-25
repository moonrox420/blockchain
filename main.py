"""
Full Stack Crypto Miner for Blockchain v3
Provides a complete mining solution with continuous operation, statistics, and monitoring.
"""
import asyncio
import argparse
import logging
import signal
import types
from blockchain import BlockchainService
from crypto import generate_wallet
from web import start_web_server
from advanced_mining import AdvancedMiningManager
from pool_client import PoolMiningManager


class CryptoMiner:
    """Full stack crypto miner with monitoring and control."""
    
    def __init__(self, db_path: str = "blockchain_v3.db", difficulty: int = 4):
        self.blockchain = BlockchainService(db_path, difficulty)
        self.miner_wallet = generate_wallet()
        self.logger = logging.getLogger(__name__)
        self.running = False
        
        # Setup logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    async def initialize(self):
        """Initialize the miner."""
        await self.blockchain.initialize()
        self.logger.info(f"Miner initialized with wallet: {self.miner_wallet.address}")
    
    async def start_mining(self):
        """Start the mining process."""
        self.running = True
        self.logger.info("Starting crypto miner...")
        
        try:
            await self.blockchain.start_mining(self.miner_wallet.address)
            
            # Main monitoring loop
            while self.running:
                await asyncio.sleep(10)
                stats = await self.blockchain.get_stats()
                balance = await self.blockchain.get_balance(self.miner_wallet.address)
                
                self.logger.info(f"Mining stats: Blocks: {stats.get('total_blocks', 0)}, "
                               f"Mempool: {stats.get('mempool_size', 0)}, "
                               f"Balance: {balance:.2f}, "
                               f"Active: {stats.get('mining_active', False)}")
                
        except Exception as e:
            self.logger.error(f"Mining error: {e}")
        finally:
            await self.blockchain.stop_mining()
            self.logger.info("Miner stopped")
    
    async def stop_mining(self):
        """Stop the mining process."""
        self.running = False
        await self.blockchain.stop_mining()
    
    def _signal_handler(self, signum: int, frame: types.FrameType | None) -> None:
        """Handle shutdown signals."""
        self.logger.info(f"Received signal {signum}, shutting down...")
        self.running = False
    
    async def run_command(self, command: str, *args: str) -> None:
        """Run a miner command."""
        if command == "balance":
            balance = await self.blockchain.get_balance(args[0] if args else self.miner_wallet.address)
            print(f"Balance: {balance:.2f}")
        elif command == "stats":
            stats = await self.blockchain.get_stats()
            for key, value in stats.items():
                print(f"{key}: {value}")
        elif command == "wallet":
            print(f"Address: {self.miner_wallet.address}")
            print(f"Private Key: {self.miner_wallet.private_key[:50]}...")
        elif command == "mine":
            # Mine a single block
            result = await self.blockchain.mine_block(self.miner_wallet.address)
            print(f"Block mined: {result.hash} (nonce: {result.nonce})")
        else:
            print(f"Unknown command: {command}")


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Full Stack Crypto Miner")
    parser.add_argument("--db", default="blockchain_v3.db", help="Database path")
    parser.add_argument("--difficulty", type=int, default=4, help="Mining difficulty")
    parser.add_argument("--command", help="Run a single command and exit")
    parser.add_argument("--args", nargs="*", help="Arguments for command")
    parser.add_argument("--web", action="store_true", help="Start web interface")
    parser.add_argument("--web-port", type=int, default=8000, help="Web interface port")
    parser.add_argument("--pool", action="store_true", help="Enable pool mining")
    parser.add_argument("--pool-host", default="pool.example.com", help="Mining pool host")
    parser.add_argument("--pool-port", type=int, default=3333, help="Mining pool port")
    parser.add_argument("--pool-user", default="worker1", help="Pool username/worker")
    parser.add_argument("--pool-pass", default="x", help="Pool password")
    parser.add_argument("--advanced", action="store_true", help="Use advanced mining manager")
    parser.add_argument("--ai", action="store_true", help="Enable AI-powered optimization")
    
    args = parser.parse_args()
    
    miner = CryptoMiner(args.db, args.difficulty)
    await miner.initialize()
    
    if args.command:
        await miner.run_command(args.command, *(args.args or []))
    else:
        tasks = []
        
        if args.web:
            # Start web server
            tasks.append(start_web_server(miner.blockchain, miner.miner_wallet, port=args.web_port))
        
        if args.advanced:
            # Use advanced mining manager
            advanced_miner = AdvancedMiningManager()
            await advanced_miner.initialize()
            tasks.append(advanced_miner.start_mining())
        elif args.pool:
            # Use pool mining
            pool_configs = [{
                "host": args.pool_host,
                "port": args.pool_port,
                "username": args.pool_user,
                "password": args.pool_pass
            }]
            pool_manager = PoolMiningManager(pool_configs)
            tasks.append(pool_manager.start_pool_mining())
        else:
            # Standard solo mining
            tasks.append(miner.start_mining())
        
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    asyncio.run(main())