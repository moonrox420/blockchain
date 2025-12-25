"""
Async database layer for the blockchain system.
Implements UTXO tracking, transaction storage, and block management.
"""
import aiosqlite
import asyncio
from typing import List, Dict, Optional, Any
from contextlib import asynccontextmanager
import json
import logging

from models_v2 import UTXO, Transaction, Block, TransactionType


class DatabaseManager:
    """Async database manager for blockchain operations."""
    
    def __init__(self, db_path: str = "blockchain_v3.db"):
        self.db_path = db_path
        self._init_lock = asyncio.Lock()
        self.logger = logging.getLogger(__name__)
    
    @asynccontextmanager
    async def get_connection(self):
        """Get database connection with proper context management."""
        conn = await aiosqlite.connect(self.db_path)
        conn.row_factory = aiosqlite.Row
        try:
            yield conn
        except Exception as e:
            await conn.rollback()
            self.logger.error(f"Database error: {e}")
            raise
        finally:
            await conn.close()
    
    async def init_database(self):
        """Initialize database schema with proper indexing."""
        async with self._init_lock:
            async with self.get_connection() as conn:
                # Enable WAL mode for better concurrency
                await conn.execute("PRAGMA journal_mode=WAL")
                await conn.execute("PRAGMA synchronous=NORMAL")
                await conn.execute("PRAGMA cache_size=10000")
                
                # Create tables
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS blocks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        block_index INTEGER UNIQUE NOT NULL,
                        timestamp REAL NOT NULL,
                        previous_hash TEXT NOT NULL,
                        nonce INTEGER NOT NULL,
                        hash TEXT UNIQUE NOT NULL,
                        version INTEGER DEFAULT 1,
                        merkle_root TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS transactions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        txid TEXT UNIQUE NOT NULL,
                        block_id INTEGER,
                        transaction_type TEXT NOT NULL,
                        timestamp REAL NOT NULL,
                        fee REAL DEFAULT 0.0,
                        version INTEGER DEFAULT 1,
                        data TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY(block_id) REFERENCES blocks(id)
                    )
                """)
                
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS utxos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        txid TEXT NOT NULL,
                        output_index INTEGER NOT NULL,
                        amount REAL NOT NULL,
                        address TEXT NOT NULL,
                        timestamp REAL NOT NULL,
                        spent BOOLEAN DEFAULT FALSE,
                        spent_in_txid TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(txid, output_index)
                    )
                """)
                
                await conn.execute("""
                    CREATE TABLE IF NOT EXISTS mempool (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        txid TEXT UNIQUE NOT NULL,
                        transaction_type TEXT NOT NULL,
                        timestamp REAL NOT NULL,
                        fee REAL DEFAULT 0.0,
                        version INTEGER DEFAULT 1,
                        data TEXT NOT NULL,
                        added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create indexes for performance
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_blocks_index ON blocks(block_index)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_blocks_hash ON blocks(hash)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_blocks_previous_hash ON blocks(previous_hash)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_txid ON transactions(txid)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_block_id ON transactions(block_id)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_transactions_address ON transactions(data)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_utxos_address ON utxos(address)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_utxos_spent ON utxos(spent)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_utxos_txid ON utxos(txid)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_mempool_txid ON mempool(txid)")
                await conn.execute("CREATE INDEX IF NOT EXISTS idx_mempool_fee ON mempool(fee)")
                
                await conn.commit()
                self.logger.info("Database initialized successfully")
    
    async def get_latest_block(self) -> Optional[Dict[str, Any]]:
        """Get the latest block from the database."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM blocks ORDER BY block_index DESC LIMIT 1"
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def get_block_by_hash(self, block_hash: str) -> Optional[Dict[str, Any]]:
        """Get block by hash."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM blocks WHERE hash = ?", (block_hash,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def get_block_by_index(self, block_index: int) -> Optional[Dict[str, Any]]:
        """Get block by index."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM blocks WHERE block_index = ?", (block_index,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def get_transaction(self, txid: str) -> Optional[Dict[str, Any]]:
        """Get transaction by ID."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM transactions WHERE txid = ?", (txid,)
            ) as cursor:
                row = await cursor.fetchone()
                return dict(row) if row else None
    
    async def get_utxos_for_address(self, address: str) -> List[UTXO]:
        """Get all unspent outputs for an address."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM utxos WHERE address = ? AND spent = FALSE ORDER BY timestamp",
                (address,)
            ) as cursor:
                rows = await cursor.fetchall()
                return [UTXO(**dict(row)) for row in rows]
    
    async def get_balance(self, address: str) -> float:
        """Calculate balance for an address."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT SUM(amount) as balance FROM utxos WHERE address = ? AND spent = FALSE",
                (address,)
            ) as cursor:
                row = await cursor.fetchone()
                return row['balance'] or 0.0
    
    async def get_mempool_transactions(self) -> List[Dict[str, Any]]:
        """Get all transactions in mempool."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "SELECT * FROM mempool ORDER BY fee DESC, added_at ASC"
            ) as cursor:
                rows = await cursor.fetchall()
                return [dict(row) for row in rows]
    
    async def add_block(self, block: Block) -> None:
        """Add a new block to the database."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "INSERT INTO blocks (block_index, timestamp, previous_hash, nonce, hash, version, merkle_root) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (block.index, block.timestamp, block.previous_hash, block.nonce, block.hash, block.version, "")
            ) as cursor:
                block_id = cursor.lastrowid
                
                # Add transactions
                for tx in block.transactions:
                    await conn.execute(
                        "INSERT INTO transactions (txid, block_id, transaction_type, timestamp, fee, version, data) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (tx.txid, block_id, tx.transaction_type.value, tx.timestamp, tx.fee, tx.version, json.dumps(tx.to_dict()))
                    )
                    
                    # Update UTXOs
                    if tx.transaction_type == TransactionType.COINBASE:
                        # Add coinbase output as UTXO
                        output = tx.outputs[0]
                        await conn.execute(
                            "INSERT INTO utxos (txid, output_index, amount, address, timestamp) VALUES (?, ?, ?, ?, ?)",
                            (tx.txid, 0, output.amount, output.address, tx.timestamp)
                        )
                    else:
                        # Mark inputs as spent
                        for i, inp in enumerate(tx.inputs):
                            await conn.execute(
                                "UPDATE utxos SET spent = TRUE, spent_in_txid = ? WHERE txid = ? AND output_index = ?",
                                (tx.txid, inp.txid, inp.output_index)
                            )
                        
                        # Add outputs as UTXOs
                        for i, output in enumerate(tx.outputs):
                            await conn.execute(
                                "INSERT INTO utxos (txid, output_index, amount, address, timestamp) VALUES (?, ?, ?, ?, ?)",
                                (tx.txid, i, output.amount, output.address, tx.timestamp)
                            )
                
                await conn.commit()
                self.logger.info(f"Block {block.index} added successfully")
    
    async def add_transaction_to_mempool(self, tx: Transaction) -> None:
        """Add transaction to mempool."""
        async with self.get_connection() as conn:
            try:
                await conn.execute(
                    "INSERT INTO mempool (txid, transaction_type, timestamp, fee, version, data) VALUES (?, ?, ?, ?, ?, ?)",
                    (tx.txid, tx.transaction_type.value, tx.timestamp, tx.fee, tx.version, json.dumps(tx.to_dict()))
                )
                await conn.commit()
                self.logger.info(f"Transaction {tx.txid} added to mempool")
            except aiosqlite.IntegrityError:
                self.logger.warning(f"Transaction {tx.txid} already in mempool")
    
    async def remove_from_mempool(self, txid: str) -> None:
        """Remove transaction from mempool."""
        async with self.get_connection() as conn:
            await conn.execute("DELETE FROM mempool WHERE txid = ?", (txid,))
            await conn.commit()
    
    async def validate_transaction(self, tx: Transaction) -> bool:
        """Validate transaction against UTXO set."""
        if tx.transaction_type == TransactionType.COINBASE:
            return True  # Coinbase transactions are always valid
        
        # Check if inputs exist and are unspent
        for inp in tx.inputs:
            async with self.get_connection() as conn:
                async with conn.execute(
                    "SELECT * FROM utxos WHERE txid = ? AND output_index = ? AND spent = FALSE",
                    (inp.txid, inp.output_index)
                ) as cursor:
                    utxo = await cursor.fetchone()
                    if not utxo:
                        self.logger.warning(f"UTXO {inp.txid}:{inp.output_index} not found or already spent")
                        return False
        
        # Check if transaction outputs are valid
        total_input = 0
        for inp in tx.inputs:
            async with self.get_connection() as conn:
                async with conn.execute(
                    "SELECT amount FROM utxos WHERE txid = ? AND output_index = ?",
                    (inp.txid, inp.output_index)
                ) as cursor:
                    row = await cursor.fetchone()
                    if row:
                        total_input += row['amount']
        
        total_output = sum(output.amount for output in tx.outputs)
        
        # Check if fee is non-negative
        if total_input < total_output:
            self.logger.warning(f"Transaction {tx.txid} has insufficient inputs")
            return False
        
        return True
    
    async def get_chain_length(self) -> int:
        """Get the current chain length."""
        async with self.get_connection() as conn:
            async with conn.execute("SELECT COUNT(*) as count FROM blocks") as cursor:
                row = await cursor.fetchone()
                return row['count'] if row else 0
    
    async def get_chain_hashes(self) -> List[str]:
        """Get all block hashes in order."""
        async with self.get_connection() as conn:
            async with conn.execute("SELECT hash FROM blocks ORDER BY block_index") as cursor:
                rows = await cursor.fetchall()
                return [row['hash'] for row in rows]
    
    async def cleanup_mempool(self, max_age_hours: int = 24) -> int:
        """Remove old transactions from mempool."""
        async with self.get_connection() as conn:
            async with conn.execute(
                "DELETE FROM mempool WHERE added_at < datetime('now', '-{} hours')".format(max_age_hours)
            ) as cursor:
                await conn.commit()
                return cursor.rowcount
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        async with self.get_connection() as conn:
            stats = {}
            
            # Block count
            async with conn.execute("SELECT COUNT(*) as count FROM blocks") as cursor:
                row = await cursor.fetchone()
                stats['block_count'] = row['count'] if row else 0
            
            # Transaction count
            async with conn.execute("SELECT COUNT(*) as count FROM transactions") as cursor:
                row = await cursor.fetchone()
                stats['transaction_count'] = row['count'] if row else 0
            
            # UTXO count
            async with conn.execute("SELECT COUNT(*) as count FROM utxos WHERE spent = FALSE") as cursor:
                row = await cursor.fetchone()
                stats['utxo_count'] = row['count'] if row else 0
            
            # Mempool size
            async with conn.execute("SELECT COUNT(*) as count FROM mempool") as cursor:
                row = await cursor.fetchone()
                stats['mempool_size'] = row['count'] if row else 0
            
            # Total supply (sum of all UTXOs)
            async with conn.execute("SELECT SUM(amount) as total FROM utxos WHERE spent = FALSE") as cursor:
                row = await cursor.fetchone()
                stats['total_supply'] = row['total'] or 0.0
            
            return stats
