"""
Enhanced Blockchain System v3.0.0

A high-performance blockchain implementation with UTXO model and async operations.
"""

__version__ = "3.0.0"
__author__ = "Blockchain Developer"
__description__ = "Enhanced blockchain with UTXO model and async operations"

# Package exports
from .crypto import generate_wallet, CryptoUtils, Wallet, ECC
from .blockchain import BlockchainService
from .database import DatabaseManager
from .models_v2 import (
    Block, Transaction, TransactionInput, TransactionOutput,
    UTXO, TransactionType
)

__all__ = [
    "generate_wallet",
    "CryptoUtils",
    "Wallet",
    "ECC",
    "BlockchainService",
    "DatabaseManager",
    "Block",
    "Transaction",
    "TransactionInput",
    "TransactionOutput",
    "UTXO",
    "TransactionType",
    "__version__"
]