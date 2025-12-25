"""
AI-Powered Mining Optimizer using Groq API for intelligent mining optimization.
"""
import asyncio
import time
import json
import os
from typing import Dict, List, Any, Optional
import logging
from dataclasses import dataclass
from groq import Groq


@dataclass
class MiningStrategy:
    """Represents a mining strategy configuration."""
    algorithm: str
    device_allocation: Dict[str, float]  # device_id -> percentage
    overclock_settings: Dict[str, Dict[str, int]]  # device_id -> {setting: value}
    pool_selection: str
    power_limit: float
    expected_profitability: float = 0.0


@dataclass
class MarketData:
    """Cryptocurrency market data."""
    price_usd: float
    market_cap: float
    volume_24h: float
    price_change_24h: float
    network_hashrate: float
    difficulty: float
    block_reward: float
    timestamp: float


"""
AI-Powered Mining Optimizer using Groq API for intelligent mining optimization.
"""
import asyncio
import time
import json
import os
from typing import Dict, List, Any, Optional
import logging
from dataclasses import dataclass
from groq import Groq


@dataclass
class MiningStrategy:
    """Represents a mining strategy configuration."""
    algorithm: str
    device_allocation: Dict[str, float]  # device_id -> percentage
    overclock_settings: Dict[str, Dict[str, int]]  # device_id -> {setting: value}
    pool_selection: str
    power_limit: float
    expected_profitability: float = 0.0


@dataclass
class MarketData:
    """Cryptocurrency market data."""
    price_usd: float
    market_cap: float
    volume_24h: float
    price_change_24h: float
    network_hashrate: float
    difficulty: float
    block_reward: float
    timestamp: float


class GroqMiningAdvisor:
    """AI advisor using Groq for mining optimization."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY environment variable not set")
        
        self.client = Groq(api_key=self.api_key)
        self.logger = logging.getLogger(__name__)

    async def optimize_mining_strategy(self, devices: List[Dict[str, Any]], 
                                     market_data: MarketData,
                                     electricity_cost: float) -> MiningStrategy:
        """Use Groq AI to optimize mining strategy."""
        
        # Prepare context for AI
        device_info = "\n".join([
            f"- {d['name']}: {d.get('hashrate', 0)} H/s, {d.get('power_consumption', 0)}W, temp: {d.get('temperature', 0)}°C"
            for d in devices
        ])
        
        market_context = f"""
        Market Data:
        - Price: ${market_data.price_usd:.2f}
        - 24h Change: {market_data.price_change_24h:.2f}%
        - Network Hashrate: {market_data.network_hashrate:.2e} H/s
        - Difficulty: {market_data.difficulty:.2e}
        - Block Reward: {market_data.block_reward}
        - Electricity Cost: ${electricity_cost}/kWh
        """
        
        prompt = f"""
        You are an expert cryptocurrency mining strategist. Analyze the following mining hardware and market conditions to create an optimal mining strategy.

        Available Mining Hardware:
        {device_info}

        {market_context}

        Based on this information, provide a mining strategy that maximizes profitability. Consider:
        1. Device allocation percentages
        2. Power management
        3. Expected profitability calculation
        4. Risk factors

        Respond with a JSON object containing:
        {{
            "device_allocation": {{"device_id": percentage, ...}},
            "power_limit": 0.0-1.0,
            "expected_profitability_usd_per_day": 0.0,
            "recommendations": "brief explanation"
        }}
        """
        
        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None, 
                lambda: self.client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=1000
                )
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # Try to parse JSON response
            try:
                result = json.loads(result_text)
            except json.JSONDecodeError:
                # Extract JSON from response if wrapped in text
                import re
                json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    raise ValueError("Could not parse AI response as JSON")
            
            # Create strategy from AI response
            strategy = MiningStrategy(
                algorithm="sha256",
                device_allocation=result.get("device_allocation", {}),
                overclock_settings={},  # AI can suggest these in future
                pool_selection="auto",
                power_limit=result.get("power_limit", 0.9),
                expected_profitability=result.get("expected_profitability_usd_per_day", 0.0)
            )
            
            self.logger.info(f"AI Strategy: ${strategy.expected_profitability:.2f}/day")
            return strategy
            
        except Exception as e:
            self.logger.error(f"AI optimization failed: {e}")
            # Return fallback strategy
            return MiningStrategy(
                algorithm="sha256",
                device_allocation={d['id']: 1.0 / len(devices) for d in devices},
                overclock_settings={},
                pool_selection="solo",
                power_limit=0.9
            )

    async def predict_profitability(self, device_hashrate: float, power_consumption: float,
                                  market_data: MarketData, electricity_cost: float) -> float:
        """Use Groq to predict mining profitability."""
        
        prompt = f"""
        Calculate the expected daily profitability for a mining device with:
        - Hashrate: {device_hashrate} H/s
        - Power consumption: {power_consumption} W
        - Electricity cost: ${electricity_cost}/kWh
        
        Market conditions:
        - Coin price: ${market_data.price_usd}
        - Network hashrate: {market_data.network_hashrate} H/s
        - Block reward: {market_data.block_reward} coins
        - Blocks per day: 144
        
        Provide only the expected daily profit/loss in USD (can be negative).
        """
        
        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=50
                )
            )
            
            result_text = response.choices[0].message.content.strip()
            
            # Extract numeric value
            import re
            match = re.search(r'-?\d+\.?\d*', result_text)
            if match:
                return float(match.group())
            else:
                return 0.0
                
        except Exception as e:
            self.logger.error(f"Profitability prediction failed: {e}")
            return 0.0

    async def get_market_analysis(self, market_data: MarketData) -> Dict[str, Any]:
        """Get AI analysis of market conditions."""
        
        prompt = f"""
        Analyze these cryptocurrency market conditions and provide mining recommendations:
        
        - Current price: ${market_data.price_usd}
        - 24h change: {market_data.price_change_24h}%
        - Market cap: ${market_data.market_cap:,.0f}
        - 24h volume: ${market_data.volume_24h:,.0f}
        - Network hashrate: {market_data.network_hashrate:,.0f} H/s
        - Mining difficulty: {market_data.difficulty:,.0f}
        
        Provide analysis in JSON format:
        {{
            "market_sentiment": "bullish/bearish/neutral",
            "mining_recommendation": "continue/pause/sell_equipment",
            "risk_level": "low/medium/high",
            "expected_price_trend": "up/down/sideways",
            "time_horizon": "short/medium/long_term"
        }}
        """
        
        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                    max_tokens=300
                )
            )
            
            result_text = response.choices[0].message.content.strip()
            
            try:
                return json.loads(result_text)
            except json.JSONDecodeError:
                return {
                    "market_sentiment": "neutral",
                    "mining_recommendation": "continue",
                    "risk_level": "medium",
                    "expected_price_trend": "sideways",
                    "time_horizon": "medium_term"
                }
                
        except Exception as e:
            self.logger.error(f"Market analysis failed: {e}")
            return {
                "market_sentiment": "neutral",
                "mining_recommendation": "continue",
                "risk_level": "medium"
            }


class AIMiningOptimizer:
    """AI-powered mining optimizer using Groq."""

    def __init__(self):
        self.advisor: Optional[GroqMiningAdvisor] = None
        self.current_strategy: Optional[MiningStrategy] = None
        self.market_data: Optional[MarketData] = None
        self.devices: List[Dict[str, Any]] = []
        self.electricity_cost = 0.12  # USD per kWh
        self.logger = logging.getLogger(__name__)

    async def initialize(self, devices: List[Dict[str, Any]]):
        """Initialize the AI optimizer."""
        self.devices = devices
        try:
            self.advisor = GroqMiningAdvisor()
            self.logger.info("Groq AI Mining Optimizer initialized")
        except ValueError as e:
            self.logger.warning(f"Groq not available: {e}")
            self.advisor = None

        # Initialize with sample market data
        self.market_data = MarketData(
            price_usd=30000.0,
            market_cap=600e9,
            volume_24h=20e9,
            price_change_24h=2.5,
            network_hashrate=300e15,  # 300 PH/s
            difficulty=25e12,
            block_reward=6.25,
            timestamp=time.time()
        )

    async def optimize_mining_strategy(self) -> MiningStrategy:
        """Generate optimal mining strategy using Groq AI."""
        if not self.advisor or not self.market_data or not self.devices:
            # Return basic strategy if AI unavailable
            return MiningStrategy(
                algorithm="sha256",
                device_allocation={d['id']: 1.0 / len(self.devices) for d in self.devices},
                overclock_settings={},
                pool_selection="solo",
                power_limit=0.9
            )

        return await self.advisor.optimize_mining_strategy(
            self.devices, self.market_data, self.electricity_cost
        )

    async def predict_profitability(self, device_hashrate: float, power_consumption: float) -> float:
        """Predict profitability using Groq AI."""
        if not self.advisor or not self.market_data:
            return 0.0

        return await self.advisor.predict_profitability(
            device_hashrate, power_consumption, self.market_data, self.electricity_cost
        )

    async def update_market_data(self, market_data: MarketData):
        """Update market data for optimization."""
        self.market_data = market_data

        # Re-optimize if AI available and market changed significantly
        if self.advisor and self.current_strategy:
            price_change = abs(market_data.price_usd - self.market_data.price_usd) / self.market_data.price_usd
            if price_change > 0.05:  # 5% price change
                self.logger.info("Market conditions changed, re-optimizing with AI")
                await self.optimize_mining_strategy()

    def get_current_strategy(self) -> Optional[MiningStrategy]:
        """Get current mining strategy."""
        return self.current_strategy

    async def get_optimization_stats(self) -> Dict[str, Any]:
        """Get optimization statistics and AI recommendations."""
        market_analysis = {}
        if self.advisor and self.market_data:
            market_analysis = await self.advisor.get_market_analysis(self.market_data)

        return {
            "current_strategy": self.current_strategy.__dict__ if self.current_strategy else None,
            "market_data": self.market_data.__dict__ if self.market_data else None,
            "device_count": len(self.devices),
            "ai_available": self.advisor is not None,
            "market_analysis": market_analysis,
            "predicted_profitability": await self.predict_profitability(1e6, 100) if self.devices else 0,
            "optimization_enabled": True
        }