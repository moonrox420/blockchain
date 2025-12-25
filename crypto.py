"""
Cryptographic utilities for the blockchain system.
Implements ECDSA digital signatures and hash functions.
"""
import hashlib
import json
from typing import Any, Optional
from Crypto.PublicKey import ECC
from Crypto.Signature import DSS
from Crypto.Hash import SHA256
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np

try:
    import pyopencl as cl
    GPU_AVAILABLE = True
except ImportError:
    GPU_AVAILABLE = False


class CryptoUtils:
    """Cryptographic utilities for blockchain operations."""
    
    # OpenCL kernel for SHA-256 mining
    SHA256_KERNEL = """
    __kernel void mine_sha256(__global const char* block_data, 
                             __global const int* block_len,
                             const int difficulty,
                             __global int* found_nonce,
                             __global char* found_hash) {
        int gid = get_global_id(0);
        int nonce = gid;
        
        // Simple SHA-256 implementation for mining
        // This is a simplified version - in production, use proper SHA-256
        uint hash[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                       0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
        
        // Mix in nonce and block data (simplified)
        for (int i = 0; i < *block_len; i++) {
            hash[i % 8] ^= (uint)block_data[i];
        }
        hash[0] ^= (uint)nonce;
        
        // Check if hash meets difficulty (starts with zeros)
        bool meets_difficulty = true;
        for (int i = 0; i < difficulty && i < 8; i++) {
            if ((hash[i / 4] >> ((3 - (i % 4)) * 8)) & 0xFF) != 0) {
                meets_difficulty = false;
                break;
            }
        }
        
        if (meets_difficulty) {
            *found_nonce = nonce;
            // Copy hash to output
            for (int i = 0; i < 32; i++) {
                found_hash[i] = (char)((hash[i / 4] >> ((3 - (i % 4)) * 8)) & 0xFF);
            }
        }
    }
    """
    
    @staticmethod
    def gpu_available() -> bool:
        """Check if GPU mining is available."""
        return GPU_AVAILABLE
    
    @staticmethod
    def mine_block_gpu(index: int, timestamp: float, transactions: list[dict[str, Any]], 
                      previous_hash: str, difficulty: int) -> tuple[str, int] | None:
        """Mine a block using GPU acceleration."""
        if not GPU_AVAILABLE:
            return None
            
        try:
            # Prepare block data
            tx_hashes = [CryptoUtils.hash_data(tx) for tx in transactions]
            tx_string = ''.join(tx_hashes)
            block_string = f"{index}{timestamp}{tx_string}{previous_hash}"
            block_data = block_string.encode()
            
            # Initialize OpenCL
            platforms = cl.get_platforms()
            if not platforms:
                return None
                
            platform = platforms[0]
            devices = platform.get_devices(device_type=cl.device_type.GPU)
            if not devices:
                devices = platform.get_devices(device_type=cl.device_type.CPU)
            if not devices:
                return None
                
            device = devices[0]
            context = cl.Context([device])
            queue = cl.CommandQueue(context)
            
            # Create buffers
            block_data_buf = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=np.array(list(block_data), dtype=np.uint8))
            block_len_buf = cl.Buffer(context, cl.mem_flags.READ_ONLY | cl.mem_flags.COPY_HOST_PTR, hostbuf=np.array([len(block_data)], dtype=np.int32))
            found_nonce_buf = cl.Buffer(context, cl.mem_flags.READ_WRITE | cl.mem_flags.COPY_HOST_PTR, hostbuf=np.array([-1], dtype=np.int32))
            found_hash_buf = cl.Buffer(context, cl.mem_flags.READ_WRITE, size=32)
            
            # Build program
            program = cl.Program(context, CryptoUtils.SHA256_KERNEL).build()
            kernel = cl.Kernel(program, "mine_sha256")
            
            # Set kernel arguments
            kernel.set_arg(0, block_data_buf)
            kernel.set_arg(1, block_len_buf)
            kernel.set_arg(2, np.int32(difficulty))
            kernel.set_arg(3, found_nonce_buf)
            kernel.set_arg(4, found_hash_buf)
            
            # Execute kernel
            global_size = (1000000,)  # 1 million nonces to try
            local_size = None
            cl.enqueue_nd_range_kernel(queue, kernel, global_size, local_size)
            
            # Read results
            found_nonce = np.empty(1, dtype=np.int32)
            found_hash = np.empty(32, dtype=np.uint8)
            cl.enqueue_copy(queue, found_nonce, found_nonce_buf)
            cl.enqueue_copy(queue, found_hash, found_hash_buf)
            
            queue.finish()
            
            if found_nonce[0] != -1:
                # Verify the result
                block_hash = CryptoUtils.hash_block(index, timestamp, transactions, previous_hash, int(found_nonce[0]))
                if block_hash.startswith('0' * difficulty):
                    return block_hash, int(found_nonce[0])
                    
        except Exception as e:
            print(f"GPU mining error: {e}")
            return None
            
        return None
    
    @staticmethod
    def hash_data(data: dict[str, Any]) -> str:
        """Create a SHA-256 hash of the given data."""
        json_string = json.dumps(data, sort_keys=True, separators=(',', ':'))
        return hashlib.sha256(json_string.encode()).hexdigest()
    
    @staticmethod
    def hash_block(index: int, timestamp: float, transactions: list[dict[str, Any]], 
                   previous_hash: str, nonce: int) -> str:
        """Create a hash for a block."""
        # Hash each transaction individually for consistency
        tx_hashes = [CryptoUtils.hash_data(tx) for tx in transactions]
        tx_string = ''.join(tx_hashes)
        block_string = f"{index}{timestamp}{tx_string}{previous_hash}{nonce}"
        return hashlib.sha256(block_string.encode()).hexdigest()
    
    @staticmethod
    def mine_block_single(index: int, timestamp: float, transactions: list[dict[str, Any]], 
                          previous_hash: str, difficulty: int, start_nonce: int, end_nonce: int) -> tuple[str, int] | None:
        """Mine a block in a range of nonces."""
        target = '0' * difficulty
        for nonce in range(start_nonce, end_nonce):
            block_hash = CryptoUtils.hash_block(index, timestamp, transactions, previous_hash, nonce)
            if block_hash.startswith(target):
                return block_hash, nonce
        return None
    
    @staticmethod
    def mine_block(index: int, timestamp: float, transactions: list[dict[str, Any]], 
                   previous_hash: str, difficulty: int, num_processes: int = mp.cpu_count()) -> tuple[str, int]:
        """Mine a block using GPU if available, otherwise CPU multiprocessing."""
        # Try GPU mining first
        gpu_result = CryptoUtils.mine_block_gpu(index, timestamp, transactions, previous_hash, difficulty)
        if gpu_result:
            return gpu_result
        
        # Fall back to CPU multiprocessing
        nonce_range = 1000000  # Adjust based on expected difficulty
        with ProcessPoolExecutor(max_workers=num_processes) as executor:
            futures = []
            for i in range(num_processes):
                start_nonce = i * nonce_range
                end_nonce = (i + 1) * nonce_range
                futures.append(executor.submit(CryptoUtils.mine_block_single, index, timestamp, transactions, previous_hash, difficulty, start_nonce, end_nonce))
            
            for future in as_completed(futures):
                result = future.result()
                if result:
                    return result
        # If no result found in range, increase range or adjust logic
        raise ValueError("Mining failed: increase nonce range or check difficulty")


class Wallet:
    """HD Wallet implementation for managing cryptographic keys."""
    
    def __init__(self, private_key: Optional[ECC.EccKey] = None):
        if private_key is None:
            self._private_key = ECC.generate(curve='P-256')
        else:
            self._private_key = private_key
        self._public_key = self._private_key.public_key()
    
    @property
    def private_key(self) -> str:
        """Get the private key in PEM format."""
        return self._private_key.export_key(format='PEM')
    
    @property
    def public_key(self) -> str:
        """Get the public key in PEM format."""
        return self._public_key.export_key(format='PEM')
    
    @property
    def address(self) -> str:
        """Generate wallet address from public key."""
        # Use SHA-256 of public key, then take first 40 chars as address
        pub_key_bytes = self._public_key.export_key(format='DER')
        return hashlib.sha256(pub_key_bytes).hexdigest()[:40]
    
    def sign_transaction(self, transaction_data: dict[str, Any]) -> str:
        """Sign transaction data with private key."""
        # Create hash of transaction data
        transaction_hash = SHA256.new(json.dumps(transaction_data, sort_keys=True).encode())
        
        # Sign the hash
        signer = DSS.new(self._private_key, 'fips-186-3')
        signature = signer.sign(transaction_hash)
        
        # Return signature as hex string
        return signature.hex()
    
    @staticmethod
    def verify_signature(public_key_pem: str, signature_hex: str, 
                        transaction_data: dict[str, Any]) -> bool:
        """Verify transaction signature."""
        try:
            # Load public key
            public_key = ECC.import_key(public_key_pem)
            
            # Create hash of transaction data
            transaction_hash = SHA256.new(json.dumps(transaction_data, sort_keys=True).encode())
            
            # Convert signature from hex to bytes
            signature = bytes.fromhex(signature_hex)
            
            # Verify signature
            verifier = DSS.new(public_key, 'fips-186-3')
            verifier.verify(transaction_hash, signature)
            return True
        except (ValueError, TypeError):
            return False


def generate_wallet() -> Wallet:
    """Generate a new wallet with random keys."""
    return Wallet()
