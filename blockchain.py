"""
Main blockchain service implementation.
Implements the core blockchain logic with UTXO model and async operations.
"""
import asyncio
import time
import logging
from typing import Dict, Optional, Any, List
from dataclasses import dataclass

from crypto import CryptoUtils, generate_wallet
from database import DatabaseManager
from models_v2 import Block, Transaction, TransactionType, TransactionInput, TransactionOutput, UTXO


@dataclass
class MiningResult:
    """Result of mining operation."""
    block: Dict[str, Any]
    nonce: int
    hash: str
    duration: float


class BlockchainService:
    """Main blockchain service with UTXO model and async operations."""
    
    def __init__(self, db_path: str = "blockchain_v3.db", difficulty: int = 4):
        self.db = DatabaseManager(db_path)
        self.difficulty = difficulty
        self.mining_reward = 10.0
        self.mining_fee = 0.1
        self.logger = logging.getLogger(__name__)
        self.mining_lock = asyncio.Lock()
        
        # Mining state
        self.mining_active = False
        self.mining_task: Optional[asyncio.Task[None]] = None
    
    async def initialize(self):
        """Initialize the blockchain service."""
        await self.db.init_database()
        
        # Create genesis block if needed
        latest_block = await self.db.get_latest_block()
        if not latest_block:
            await self._create_genesis_block()
            self.logger.info("Genesis block created")
        else:
            self.logger.info(f"Blockchain initialized with {latest_block['block_index']} blocks")
    
    async def _create_genesis_block(self):
        """Create the genesis block."""
        # Create coinbase transaction
        genesis_wallet = generate_wallet()
        coinbase_tx = Transaction(
            inputs=[],
            outputs=[TransactionOutput(
                amount=self.mining_reward,
                address=genesis_wallet.address
            )],
            transaction_type=TransactionType.COINBASE,
            timestamp=1600000000.0,
            fee=0.0,
            version=1
        )
        
        # Create genesis block
        genesis_block = Block(
            index=0,
            timestamp=1600000000.0,
            transactions=[coinbase_tx],
            previous_hash="0" * 64,
            nonce=0,
            version=1
        )
        
        # Mine the genesis block
        target = "0" * self.difficulty
        nonce = 0
        while True:
            block_hash = CryptoUtils.hash_block(
                genesis_block.index,
                genesis_block.timestamp,
                [tx.to_dict() for tx in genesis_block.transactions],
                genesis_block.previous_hash,
                nonce
            )
            if block_hash.startswith(target):
                genesis_block.nonce = nonce
                break
            nonce += 1
        
        # Add to database
        await self.db.add_block(genesis_block)
    
    async def create_transaction(self, sender: str, receiver: str, amount: float, 
                               private_key: str, fee: float = 0.1) -> Transaction:
        """Create a new transaction."""
        # Get UTXOs for sender
        utxos: List[UTXO] = await self.db.get_utxos_for_address(sender)
        
        if not utxos:
            raise ValueError("No UTXOs available for sender")
        
        # Calculate required amount
        required_amount = amount + fee
        selected_utxos: List[UTXO] = []
        total_selected = 0.0
        
        # Select UTXOs
        for utxo in utxos:
            selected_utxos.append(utxo)
            total_selected += utxo.amount
            if total_selected >= required_amount:
                break
        
        if total_selected < required_amount:
            raise ValueError("Insufficient funds")
        
        # Create transaction inputs
        inputs: List[TransactionInput] = []
        for utxo in selected_utxos:
            inputs.append(TransactionInput(
                txid=utxo.txid,
                output_index=utxo.index,
                signature="",  # Will be signed
                public_key=""  # Will be filled
            ))
        
        # Create transaction outputs
        outputs: List[TransactionOutput] = [
            TransactionOutput(
                amount=amount,
                address=receiver
            )
        ]
        
        # Add change output if needed
        if total_selected > required_amount:
            change = total_selected - required_amount
            outputs.append(TransactionOutput(
                amount=change,
                address=sender
            ))
        
        # Create transaction object
        transaction = Transaction(
            inputs=inputs,
            outputs=outputs,
            transaction_type=TransactionType.REGULAR,
            timestamp=time.time(),
            fee=fee,
            version=1
        )
        
        # Sign transaction
        # Note: In a real implementation, we would sign each input properly
        # For now, we'll add a dummy signature
        for i, inp in enumerate(transaction.inputs):
            inp.signature = f"signature_{i}"
            inp.public_key = sender
        
        # Validate transaction
        if not await self._validate_transaction(transaction):
            raise ValueError("Transaction validation failed")
        
        # Add to mempool
        await self.db.add_transaction_to_mempool(transaction)
        
        return transaction
    
    async def _validate_transaction(self, transaction: Transaction) -> bool:
        """Validate a transaction."""
        # Check transaction structure
        if not transaction.inputs or not transaction.outputs:
            return False
        
        # For coinbase transactions, no further validation needed
        if transaction.transaction_type == TransactionType.COINBASE:
            return True
        
        # Check amounts
        total_input = 0.0
        for inp in transaction.inputs:
            utxo = await self.db.get_transaction(inp.txid)
            if not utxo:
                return False
            # Find the output in the transaction
            if inp.output_index < len(utxo["outputs"]):
                total_input += utxo["outputs"][inp.output_index]["amount"]
        
        total_output = sum(output.amount for output in transaction.outputs)
        
        if total_output > total_input:
            return False
        
        return True
    
    async def mine_block(self, miner_address: str) -> MiningResult:
        """Mine a new block."""
        async with self.mining_lock:
            if self.mining_active:
                raise ValueError("Mining already in progress")
            
            self.mining_active = True
            
            try:
                # Get mempool transactions
                mempool_txs = await self.db.get_mempool_transactions()
                
                # Get latest block
                latest_block = await self.db.get_latest_block()
                if not latest_block:
                    raise ValueError("No genesis block found")
                
                # Create coinbase transaction
                coinbase_tx = Transaction(
                    inputs=[],
                    outputs=[TransactionOutput(
                        amount=self.mining_reward,
                        address=miner_address
                    )],
                    transaction_type=TransactionType.COINBASE,
                    timestamp=time.time(),
                    fee=0.0,
                    version=1
                )
                
                # Convert mempool transactions to objects
                mempool_tx_objects = [Transaction.from_dict(tx) for tx in mempool_txs]
                
                # Create block
                block = Block(
                    index=latest_block["block_index"] + 1,
                    timestamp=time.time(),
                    transactions=[coinbase_tx] + mempool_tx_objects,
                    previous_hash=latest_block["hash"],
                    nonce=0,
                    version=1
                )
                
                # Proof of Work
                target = "0" * self.difficulty
                start_time = time.time()
                nonce = 0
                
                while True:
                    block_hash = CryptoUtils.hash_block(
                        block.index,
                        block.timestamp,
                        [tx.to_dict() for tx in block.transactions],
                        block.previous_hash,
                        nonce
                    )
                    
                    if block_hash.startswith(target):
                        block.nonce = nonce
                        break
                    
                    nonce += 1
                    
                    # Check if mining was cancelled
                    if not self.mining_active:
                        raise ValueError("Mining cancelled")
                
                duration = time.time() - start_time
                
                # Add block to database
                await self.db.add_block(block)
                
                # Remove transactions from mempool
                for tx in mempool_tx_objects:
                    await self.db.remove_from_mempool(tx.txid)
                
                return MiningResult(
                    block=block.to_dict(),
                    nonce=nonce,
                    hash=block.hash,
                    duration=duration
                )
                
            finally:
                self.mining_active = False
    
    async def start_mining(self, miner_address: str):
        """Start continuous mining."""
        if self.mining_task and not self.mining_task.done():
            raise ValueError("Mining already in progress")
        
        self.mining_task = asyncio.create_task(self._mining_loop(miner_address))
        return self.mining_task
    
    async def stop_mining(self):
        """Stop mining."""
        if self.mining_task:
            self.mining_active = False
            self.mining_task.cancel()
            try:
                await self.mining_task
            except asyncio.CancelledError:
                pass
            self.mining_task = None
    
    async def _mining_loop(self, miner_address: str):
        """Continuous mining loop."""
        while self.mining_active:
            try:
                result = await self.mine_block(miner_address)
                self.logger.info(f"Block mined: {result.hash} (nonce: {result.nonce}, duration: {result.duration:.2f}s)")
                
                # Wait a bit before next mining attempt
                await asyncio.sleep(1)
                
            except Exception as e:
                self.logger.error(f"Mining error: {e}")
                await asyncio.sleep(5)
    
    async def get_balance(self, address: str) -> float:
        """Get balance for an address."""
        return await self.db.get_balance(address)
    
    async def get_chain_length(self) -> int:
        """Get current chain length."""
        return await self.db.get_chain_length()
    
    async def get_block(self, block_hash: str) -> Optional[Dict[str, Any]]:
        """Get block by hash."""
        return await self.db.get_block_by_hash(block_hash)
    
    async def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
        """Get transaction by ID."""
        return await self.db.get_transaction(txid)
    
    async def get_mempool_size(self) -> int:
        """Get mempool size."""
        mempool = await self.db.get_mempool_transactions()
        return len(mempool)
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get blockchain statistics."""
        stats = await self.db.get_stats()
        stats["mining_active"] = self.mining_active
        stats["difficulty"] = self.difficulty
        stats["mining_reward"] = self.mining_reward
        return stats
    
    async def cleanup_mempool(self, max_age_hours: int = 24) -> int:
        """Clean up old mempool transactions."""
        return await self.db.cleanup_mempool(max_age_hours)
