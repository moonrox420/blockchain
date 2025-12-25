"""
Data models for the blockchain system.
Implements UTXO model, transactions, and blocks with proper validation.
"""
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional, Any, Union
from enum import Enum

from crypto import CryptoUtils, Wallet, ECC


class TransactionType(Enum):
    """Types of transactions."""
    REGULAR = "regular"
    COINBASE = "coinbase"  # Mining reward


@dataclass
class UTXO:
    """Unspent Transaction Output."""
    txid: str
    index: int
    amount: float
    address: str
    timestamp: float
    
    def to_dict(self) -> Dict[str, Union[str, int, float]]:
        return asdict(self)


@dataclass
class TransactionInput:
    """Transaction input referencing a UTXO."""
    txid: str
    output_index: int
    signature: str
    public_key: str
    
    def to_dict(self) -> Dict[str, Union[str, int]]:
        return asdict(self)


@dataclass
class TransactionOutput:
    """Transaction output creating a new UTXO."""
    amount: float
    address: str
    
    def to_dict(self) -> Dict[str, Union[str, float]]:
        return asdict(self)


@dataclass
class Transaction:
    """Enhanced transaction with UTXO model and signatures."""
    inputs: List[TransactionInput]
    outputs: List[TransactionOutput]
    transaction_type: TransactionType
    timestamp: float
    fee: float = 0.0
    version: int = 1
    
    def __post_init__(self):
        """Validate transaction after initialization."""
        self._validate()
    
    def _validate(self):
        """Validate transaction structure and amounts."""
        if not self.inputs and self.transaction_type != TransactionType.COINBASE:
            raise ValueError("Transaction must have at least one input")
        
        if not self.outputs:
            raise ValueError("Transaction must have at least one output")
        
        if self.transaction_type == TransactionType.COINBASE:
            if len(self.inputs) != 0:
                raise ValueError("Coinbase transaction must have no inputs")
            if len(self.outputs) != 1:
                raise ValueError("Coinbase transaction must have exactly one output")
        
        # Validate amounts
        total_input = sum(output.amount for output in self.outputs)
        if self.transaction_type != TransactionType.COINBASE:
            # For regular transactions, inputs should be validated against UTXO set
            pass
        
        if total_input <= 0:
            raise ValueError("Transaction outputs must have positive amounts")
    
    @property
    def txid(self) -> str:
        """Calculate transaction ID (hash)."""
        data: Dict[str, Any] = {
            "inputs": [inp.to_dict() for inp in self.inputs],
            "outputs": [out.to_dict() for out in self.outputs],
            "transaction_type": self.transaction_type.value,
            "timestamp": self.timestamp,
            "fee": self.fee,
            "version": self.version
        }
        return CryptoUtils.hash_data(data)
    
    def to_dict(self) -> Dict[str, Union[str, List[Dict[str, Any]], float, int]]:
        """Convert transaction to dictionary."""
        return {
            "txid": self.txid,
            "inputs": [inp.to_dict() for inp in self.inputs],
            "outputs": [out.to_dict() for out in self.outputs],
            "transaction_type": self.transaction_type.value,
            "timestamp": self.timestamp,
            "fee": self.fee,
            "version": self.version
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Transaction':
        """Create transaction from dictionary."""
        inputs = [TransactionInput(**inp) for inp in data["inputs"]]
        outputs = [TransactionOutput(**out) for out in data["outputs"]]
        return cls(
            inputs=inputs,
            outputs=outputs,
            transaction_type=TransactionType(data["transaction_type"]),
            timestamp=data["timestamp"],
            fee=data.get("fee", 0.0),
            version=data.get("version", 1)
        )
    
    def sign_input(self, input_index: int, private_key: str) -> None:
        """Sign a specific input with private key."""
        if input_index >= len(self.inputs):
            raise ValueError("Input index out of range")
        
        # Create data to sign (excluding signatures)
        sign_data: Dict[str, Any] = {
            "txid": self.txid,
            "input_index": input_index,
            "transaction_data": {
                "inputs": [inp.to_dict() for inp in self.inputs],
                "outputs": [out.to_dict() for out in self.outputs],
                "transaction_type": self.transaction_type.value,
                "timestamp": self.timestamp,
                "fee": self.fee,
                "version": self.version
            }
        }
        
        # Sign the data
        private_key_obj = ECC.import_key(private_key)
        wallet = Wallet(private_key_obj)
        signature = wallet.sign_transaction(sign_data)
        self.inputs[input_index].signature = signature


@dataclass
class Block:
    """Enhanced block with UTXO support."""
    def __init__(self, index: int, timestamp: float, transactions: List[Transaction], 
                 previous_hash: str, nonce: int, version: int = 1):
        self.index = index
        self.timestamp = timestamp
        self.transactions = transactions
        self.previous_hash = previous_hash
        self.nonce = nonce
        self.version = version
        self.__post_init__()
    
    def __post_init__(self):
        """Validate block after initialization."""
        self._validate()
    
    def _validate(self):
        """Validate block structure."""
        if self.index < 0:
            raise ValueError("Block index must be non-negative")
        
        if self.timestamp <= 0:
            raise ValueError("Block timestamp must be positive")
        
        if not self.transactions:
            raise ValueError("Block must contain at least one transaction")
        
        # First transaction must be coinbase
        if self.transactions[0].transaction_type != TransactionType.COINBASE:
            raise ValueError("First transaction in block must be coinbase")
        
        # Validate transaction timestamps
        for tx in self.transactions:
            if tx.timestamp > self.timestamp:
                raise ValueError("Transaction timestamp cannot be in the future")
    
    @property
    def hash(self) -> str:
        """Calculate block hash."""
        return CryptoUtils.hash_block(
            self.index,
            self.timestamp,
            [tx.to_dict() for tx in self.transactions],
            self.previous_hash,
            self.nonce
        )
    
    def to_dict(self) -> Dict[str, Union[int, float, List[Dict[str, Any]], str]]:
        """Convert block to dictionary."""
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "hash": self.hash,
            "version": self.version
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Block':
        """Create block from dictionary."""
        transactions = [Transaction.from_dict(tx) for tx in data["transactions"]]
        return cls(
            index=data["index"],
            timestamp=data["timestamp"],
            transactions=transactions,
            previous_hash=data["previous_hash"],
            nonce=data["nonce"],
            version=data.get("version", 1)
        )


@dataclass
class BlockHeader:
    """Block header for simplified block representation."""
    index: int
    timestamp: float
    merkle_root: str
    previous_hash: str
    nonce: int
    version: int = 1
    
    @property
    def hash(self) -> str:
        """Calculate block header hash."""
        data: Dict[str, Any] = {
            "index": self.index,
            "timestamp": self.timestamp,
            "merkle_root": self.merkle_root,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "version": self.version
        }
        return CryptoUtils.hash_data(data)
    
    def to_dict(self) -> Dict[str, Union[str, int, float]]:
        """Convert block header to dictionary."""
        return asdict(self)


class WalletManager:
    """Manager for wallet operations."""
    
    def __init__(self):
        self.wallets: Dict[str, Wallet] = {}
    
    def create_wallet(self, name: str) -> Wallet:
        """Create a new wallet."""
        from .crypto import generate_wallet
        wallet = generate_wallet()
        self.wallets[name] = wallet
        return wallet
    
    def get_wallet(self, name: str) -> Optional[Wallet]:
        """Get wallet by name."""
        return self.wallets.get(name)
    
    def list_wallets(self) -> List[str]:
        """List all wallet names."""
        return list(self.wallets.keys())
    
    def import_wallet(self, name: str, private_key_pem: str) -> Wallet:
        """Import wallet from private key."""
        private_key = ECC.import_key(private_key_pem)
        wallet = Wallet(private_key)
        self.wallets[name] = wallet
        return wallet
