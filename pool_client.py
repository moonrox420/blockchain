"""
Mining pool client for distributed mining.
Supports Stratum protocol for connecting to mining pools.
"""
import asyncio
import json
import hashlib
import socket
import time
from typing import Optional, Dict, Any, Tuple
import logging


class MiningPoolClient:
    """Client for connecting to mining pools using Stratum protocol."""

    def __init__(self, pool_host: str, pool_port: int, username: str, password: str = "x"):
        self.pool_host = pool_host
        self.pool_port = pool_port
        self.username = username
        self.password = password
        self.socket: Optional[socket.socket] = None
        self.connected = False
        self.extranonce1 = ""
        self.extranonce2_size = 0
        self.job_id = ""
        self.prev_hash = ""
        self.coinb1 = ""
        self.coinb2 = ""
        self.merkle_branch = []
        self.version = ""
        self.nbits = ""
        self.ntime = ""
        self.clean_jobs = False
        self.logger = logging.getLogger(__name__)

    async def connect(self) -> bool:
        """Connect to the mining pool."""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10)
            self.socket.connect((self.pool_host, self.pool_port))
            self.connected = True
            self.logger.info(f"Connected to pool {self.pool_host}:{self.pool_port}")

            # Send subscribe message
            await self._send_subscribe()
            return True
        except Exception as e:
            self.logger.error(f"Failed to connect to pool: {e}")
            return False

    async def disconnect(self):
        """Disconnect from the mining pool."""
        if self.socket:
            self.socket.close()
        self.connected = False

    async def _send_subscribe(self):
        """Send subscribe message to pool."""
        subscribe_msg = {
            "id": 1,
            "method": "mining.subscribe",
            "params": ["BlockchainMiner/1.0"]
        }
        await self._send_message(subscribe_msg)

        # Send authorize message
        authorize_msg = {
            "id": 2,
            "method": "mining.authorize",
            "params": [self.username, self.password]
        }
        await self._send_message(authorize_msg)

    async def _send_message(self, message: Dict[str, Any]):
        """Send JSON-RPC message to pool."""
        if not self.socket:
            return

        json_msg = json.dumps(message) + "\n"
        self.socket.send(json_msg.encode())

    async def receive_messages(self):
        """Receive and process messages from pool."""
        if not self.socket:
            return

        buffer = ""
        while self.connected:
            try:
                data = self.socket.recv(4096).decode()
                if not data:
                    break

                buffer += data
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    if line.strip():
                        await self._process_message(json.loads(line))
            except Exception as e:
                self.logger.error(f"Error receiving message: {e}")
                break

    async def _process_message(self, message: Dict[str, Any]):
        """Process incoming message from pool."""
        if "method" in message:
            method = message["method"]
            params = message.get("params", [])

            if method == "mining.notify":
                await self._handle_notify(params)
            elif method == "mining.set_difficulty":
                await self._handle_set_difficulty(params)
            elif method == "mining.set_extranonce":
                await self._handle_set_extranonce(params)

        elif "result" in message:
            result = message["result"]
            msg_id = message.get("id")

            if msg_id == 1:  # Subscribe response
                if result and len(result) >= 3:
                    self.extranonce1 = result[1]
                    self.extranonce2_size = result[2]
                    self.logger.info(f"Subscribed: extranonce1={self.extranonce1}, size={self.extranonce2_size}")
            elif msg_id == 2:  # Authorize response
                if result:
                    self.logger.info("Authorized successfully")
                else:
                    self.logger.error("Authorization failed")

    async def _handle_notify(self, params):
        """Handle mining.notify message."""
        if len(params) < 9:
            return

        self.job_id = params[0]
        self.prev_hash = params[1]
        self.coinb1 = params[2]
        self.coinb2 = params[3]
        self.merkle_branch = params[4]
        self.version = params[5]
        self.nbits = params[6]
        self.ntime = params[7]
        self.clean_jobs = params[8]

        self.logger.info(f"New job: {self.job_id}")

    async def _handle_set_difficulty(self, params):
        """Handle mining.set_difficulty message."""
        if params:
            difficulty = params[0]
            self.logger.info(f"Difficulty set to: {difficulty}")

    async def _handle_set_extranonce(self, params):
        """Handle mining.set_extranonce message."""
        if params:
            self.extranonce1 = params[0]
            self.extranonce2_size = params[1]
            self.logger.info(f"Extranonce updated: {self.extranonce1}, size={self.extranonce2_size}")

    def build_merkle_root(self, coinbase_hash: str) -> str:
        """Build merkle root from coinbase and merkle branches."""
        # Simplified merkle root calculation
        root = coinbase_hash
        for branch in self.merkle_branch:
            root = hashlib.sha256(hashlib.sha256((root + branch).encode()).digest()).hexdigest()
        return root

    def build_block_header(self, merkle_root: str, nonce: int) -> str:
        """Build block header for mining."""
        header = (
            self.version +
            self.prev_hash +
            merkle_root +
            self.ntime +
            self.nbits +
            f"{nonce:08x}"
        )
        return header

    async def submit_share(self, nonce: int, job_id: str):
        """Submit a mining share to the pool."""
        if not self.connected or not self.socket:
            return

        submit_msg = {
            "id": 3,
            "method": "mining.submit",
            "params": [
                self.username,
                job_id,
                self.extranonce2,
                self.ntime,
                f"{nonce:08x}"
            ]
        }
        await self._send_message(submit_msg)
        self.logger.info(f"Submitted share: nonce={nonce}")


class PoolMiningManager:
    """Manager for pool mining operations."""

    def __init__(self, pool_configs: list[Dict[str, Any]]):
        self.pool_configs = pool_configs
        self.current_pool: Optional[MiningPoolClient] = None
        self.active = False
        self.logger = logging.getLogger(__name__)

    async def start_pool_mining(self):
        """Start pool mining with failover support."""
        self.active = True

        while self.active:
            for pool_config in self.pool_configs:
                if not self.active:
                    break

                pool = MiningPoolClient(
                    pool_config["host"],
                    pool_config["port"],
                    pool_config["username"],
                    pool_config.get("password", "x")
                )

                if await pool.connect():
                    self.current_pool = pool
                    self.logger.info(f"Connected to pool: {pool_config['host']}")

                    try:
                        # Start message receiving loop
                        await pool.receive_messages()
                    except Exception as e:
                        self.logger.error(f"Pool connection error: {e}")
                    finally:
                        await pool.disconnect()

                # Wait before trying next pool
                await asyncio.sleep(5)

    async def stop_pool_mining(self):
        """Stop pool mining."""
        self.active = False
        if self.current_pool:
            await self.current_pool.disconnect()