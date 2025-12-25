"""
Demo script for the enhanced blockchain system.
Shows how to use the UTXO-based blockchain with async operations.
"""
import asyncio
import time
from crypto import generate_wallet
from blockchain import BlockchainService


async def demo():
    """Run the blockchain demo."""
    print("🚀 Starting Enhanced Blockchain Demo")
    print("=" * 50)
    
    # Initialize blockchain
    blockchain = BlockchainService(difficulty=3)  # Lower difficulty for demo
    await blockchain.initialize()
    print("✅ Blockchain initialized")
    
    # Create wallets
    print("\n👛 Creating wallets...")
    alice_wallet = generate_wallet()
    bob_wallet = generate_wallet()
    miner_wallet = generate_wallet()
    
    print(f"Alice address: {alice_wallet.address}")
    print(f"Bob address: {bob_wallet.address}")
    print(f"Miner address: {miner_wallet.address}")
    
    # Check initial balances
    print("\n💰 Checking initial balances...")
    alice_balance = await blockchain.get_balance(alice_wallet.address)
    bob_balance = await blockchain.get_balance(bob_wallet.address)
    miner_balance = await blockchain.get_balance(miner_wallet.address)
    
    print(f"Alice balance: {alice_balance}")
    print(f"Bob balance: {bob_balance}")
    print(f"Miner balance: {miner_balance}")
    
    # Mine first block (gets mining reward)
    print("\n⛏️  Mining first block...")
    start_time = time.time()
    result = await blockchain.mine_block(miner_wallet.address)
    duration = time.time() - start_time
    
    print(f"✅ Block mined!")
    print(f"   Block hash: {result.hash[:16]}...")
    print(f"   Nonce: {result.nonce}")
    print(f"   Duration: {duration:.2f}s")
    print(f"   Transactions: {len(result.block['transactions'])}")
    
    # Check balances after mining
    print("\n💰 Checking balances after mining...")
    miner_balance = await blockchain.get_balance(miner_wallet.address)
    print(f"Miner balance: {miner_balance} (got mining reward)")
    
    # Create a transaction
    print("\n💸 Creating transaction (Alice -> Bob)...")
    try:
        transaction = await blockchain.create_transaction(
            sender=alice_wallet.address,
            receiver=bob_wallet.address,
            amount=5.0,
            private_key=alice_wallet.private_key,
            fee=0.1
        )
        print(f"✅ Transaction created!")
        print(f"   Transaction ID: {transaction['txid']}")
        print(f"   Amount: 5.0")
        print(f"   Fee: 0.1")
    except Exception as e:
        print(f"❌ Transaction failed: {e}")
        print("   (This is expected since Alice has no UTXOs yet)")
    
    # Mine another block to include the transaction
    print("\n⛏️  Mining second block...")
    result = await blockchain.mine_block(miner_wallet.address)
    print(f"✅ Block mined!")
    print(f"   Block hash: {result.hash[:16]}...")
    print(f"   Transactions: {len(result.block['transactions'])}")
    
    # Check final stats
    print("\n📊 Final statistics...")
    stats = await blockchain.get_stats()
    print(f"Chain length: {stats['block_count']}")
    print(f"Total transactions: {stats['transaction_count']}")
    print(f"UTXO count: {stats['utxo_count']}")
    print(f"Mempool size: {stats['mempool_size']}")
    print(f"Total supply: {stats['total_supply']}")
    
    print("\n🎉 Demo completed successfully!")
    print("=" * 50)


async def demo_continuous_mining():
    """Demo continuous mining."""
    print("\n🔄 Starting continuous mining demo...")
    
    blockchain = BlockchainService(difficulty=2)  # Very low difficulty for demo
    await blockchain.initialize()
    
    miner_wallet = generate_wallet()
    
    # Start mining
    print("Starting continuous mining...")
    task = await blockchain.start_mining(miner_wallet.address)
    
    # Let it mine for 10 seconds
    await asyncio.sleep(10)
    
    # Stop mining
    await blockchain.stop_mining()
    print("Stopped mining after 10 seconds")
    
    # Check results
    stats = await blockchain.get_stats()
    print(f"Blocks mined: {stats['block_count']}")
    balance = await blockchain.get_balance(miner_wallet.address)
    print(f"Miner balance: {balance}")


if __name__ == "__main__":
    print("Enhanced Blockchain System Demo")
    print("Features: UTXO model, async operations, proper validation")
    print()
    
    # Run basic demo
    asyncio.run(demo())
    
    # Run continuous mining demo
    asyncio.run(demo_continuous_mining())
