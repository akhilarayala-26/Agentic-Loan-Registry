"""
On-Chain Agent - Web3 Agent
Logs audit results to the Avalanche Fuji testnet blockchain.
"""

import os
import json
import hashlib
from typing import Optional
from datetime import datetime


# Try to import Web3
try:
    from web3 import Web3
    from web3.middleware import geth_poa_middleware
    WEB3_AVAILABLE = True
except ImportError:
    WEB3_AVAILABLE = False


# AuditRegistry ABI (minimal for interaction)
AUDIT_REGISTRY_ABI = [
    {
        "inputs": [
            {"internalType": "bytes32", "name": "auditHash", "type": "bytes32"},
            {"internalType": "string", "name": "summary", "type": "string"}
        ],
        "name": "logAudit",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "auditHash", "type": "bytes32"}],
        "name": "getAudit",
        "outputs": [
            {"internalType": "string", "name": "summary", "type": "string"},
            {"internalType": "address", "name": "auditor", "type": "address"},
            {"internalType": "uint256", "name": "timestamp", "type": "uint256"}
        ],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [{"internalType": "bytes32", "name": "auditHash", "type": "bytes32"}],
        "name": "auditExists",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "inputs": [],
        "name": "getAuditCount",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function"
    },
    {
        "anonymous": False,
        "inputs": [
            {"indexed": True, "internalType": "bytes32", "name": "auditHash", "type": "bytes32"},
            {"indexed": False, "internalType": "string", "name": "summary", "type": "string"},
            {"indexed": True, "internalType": "address", "name": "auditor", "type": "address"},
            {"indexed": False, "internalType": "uint256", "name": "timestamp", "type": "uint256"}
        ],
        "name": "AuditLogged",
        "type": "event"
    }
]


class OnChainAgent:
    """
    On-Chain Agent that logs audit results to Avalanche Fuji testnet.
    
    This agent:
    1. Receives critical risk findings from the Auditor Agent
    2. Computes a SHA256 hash of the audit data
    3. Signs and submits a transaction to the AuditRegistry contract
    4. Returns the transaction hash as proof
    
    Supports simulation mode for testing without actual blockchain transactions.
    """
    
    # Avalanche Fuji testnet configuration
    DEFAULT_RPC_URL = "https://api.avax-test.network/ext/bc/C/rpc"
    DEFAULT_CHAIN_ID = 43113
    
    def __init__(
        self,
        provider_url: Optional[str] = None,
        private_key: Optional[str] = None,
        contract_address: Optional[str] = None,
        simulation_mode: Optional[bool] = None
    ):
        """
        Initialize the On-Chain Agent.
        
        Args:
            provider_url: Web3 RPC provider URL
            private_key: Private key for signing transactions
            contract_address: Deployed AuditRegistry contract address
            simulation_mode: If True, simulates transactions without sending
        """
        self.provider_url = provider_url or os.getenv("WEB3_PROVIDER_URL", self.DEFAULT_RPC_URL)
        self.private_key = private_key or os.getenv("PRIVATE_KEY")
        self.contract_address = contract_address or os.getenv("CONTRACT_ADDRESS")
        self.chain_id = int(os.getenv("CHAIN_ID", self.DEFAULT_CHAIN_ID))
        
        # Determine simulation mode
        if simulation_mode is not None:
            self.simulation_mode = simulation_mode
        else:
            sim_env = os.getenv("SIMULATION_MODE", "true").lower()
            self.simulation_mode = sim_env in ("true", "1", "yes")
        
        self.web3 = None
        self.contract = None
        self.account = None
        
        if WEB3_AVAILABLE and not self.simulation_mode:
            self._init_web3()
    
    def _init_web3(self):
        """Initialize Web3 connection and contract."""
        try:
            self.web3 = Web3(Web3.HTTPProvider(self.provider_url))
            
            # Add POA middleware for Avalanche
            self.web3.middleware_onion.inject(geth_poa_middleware, layer=0)
            
            if self.web3.is_connected():
                print(f"✅ Connected to Avalanche Fuji: {self.provider_url}")
                
                # Set up account if private key provided
                if self.private_key:
                    self.account = self.web3.eth.account.from_key(self.private_key)
                    print(f"🔑 Wallet address: {self.account.address}")
                
                # Set up contract if address provided
                if self.contract_address and self.web3.is_address(self.contract_address):
                    self.contract = self.web3.eth.contract(
                        address=self.web3.to_checksum_address(self.contract_address),
                        abi=AUDIT_REGISTRY_ABI
                    )
                    print(f"📜 Contract loaded: {self.contract_address}")
            else:
                print("⚠️ Could not connect to Web3 provider")
        except Exception as e:
            print(f"⚠️ Web3 initialization error: {e}")
    
    def compute_audit_hash(self, audit_data: dict) -> tuple:
        """
        Compute SHA256 hash of audit data.
        
        Args:
            audit_data: Dictionary containing audit findings
            
        Returns:
            Tuple of (bytes32 hash for contract, hex string for display)
        """
        # Create deterministic string from audit data
        hash_input = json.dumps({
            "timestamp": audit_data.get("timestamp", datetime.utcnow().isoformat()),
            "total_loans": audit_data.get("total_loans", 0),
            "critical_count": audit_data.get("critical_count", 0),
            "high_risk_count": audit_data.get("high_risk_count", 0),
            "total_principal_at_risk": audit_data.get("total_principal_at_risk", 0),
            "critical_loan_ids": [l.get("loan_id") for l in audit_data.get("critical_loans", [])]
        }, sort_keys=True)
        
        # Compute SHA256 hash
        hash_bytes = hashlib.sha256(hash_input.encode()).digest()
        hash_hex = "0x" + hash_bytes.hex()
        
        return hash_bytes, hash_hex
    
    def create_summary_for_chain(self, audit_data: dict) -> str:
        """
        Create a concise summary for on-chain storage (max 500 chars).
        
        Args:
            audit_data: Audit results dictionary
            
        Returns:
            Concise summary string
        """
        critical_count = audit_data.get("critical_count", 0)
        high_count = audit_data.get("high_risk_count", 0)
        total = audit_data.get("total_loans", 0)
        at_risk = audit_data.get("total_principal_at_risk", 0)
        
        summary = (
            f"Audit: {total} loans | "
            f"Critical: {critical_count} | "
            f"High: {high_count} | "
            f"At Risk: ${at_risk:,.0f}"
        )
        
        # Truncate if necessary
        if len(summary) > 500:
            summary = summary[:497] + "..."
        
        return summary
    
    def log_audit(self, audit_data: dict) -> dict:
        """
        Log audit results on-chain.
        
        Args:
            audit_data: Audit results from Auditor Agent
            
        Returns:
            Dictionary with transaction details or simulation results
        """
        result = {
            "success": False,
            "simulation": self.simulation_mode,
            "audit_hash": None,
            "tx_hash": None,
            "block_number": None,
            "gas_used": None,
            "error": None
        }
        
        try:
            # Compute audit hash
            hash_bytes, hash_hex = self.compute_audit_hash(audit_data)
            result["audit_hash"] = hash_hex
            
            # Create summary
            summary = self.create_summary_for_chain(audit_data)
            result["summary"] = summary
            
            if self.simulation_mode:
                # Simulation mode - no actual transaction
                result["success"] = True
                result["tx_hash"] = f"0x{'0' * 64}"  # Simulated tx hash
                result["block_number"] = 0
                result["gas_used"] = 50000
                result["message"] = "SIMULATION: Transaction not sent. Set SIMULATION_MODE=false to send real transactions."
                
                print(f"🔄 SIMULATION MODE - Audit hash: {hash_hex}")
                print(f"   Summary: {summary}")
                
                return result
            
            # Real transaction
            if not all([self.web3, self.contract, self.account]):
                result["error"] = "Web3/Contract/Account not properly initialized"
                return result
            
            # Check if audit already exists
            if self.contract.functions.auditExists(hash_bytes).call():
                result["error"] = "Audit already logged on-chain"
                return result
            
            # Build transaction
            nonce = self.web3.eth.get_transaction_count(self.account.address)
            gas_price = self.web3.eth.gas_price
            
            tx = self.contract.functions.logAudit(
                hash_bytes,
                summary
            ).build_transaction({
                'chainId': self.chain_id,
                'gas': 200000,
                'gasPrice': gas_price,
                'nonce': nonce
            })
            
            # Sign and send transaction
            signed_tx = self.web3.eth.account.sign_transaction(tx, self.private_key)
            tx_hash = self.web3.eth.send_raw_transaction(signed_tx.rawTransaction)
            
            print(f"📤 Transaction sent: {tx_hash.hex()}")
            
            # Wait for receipt
            receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
            
            result["success"] = receipt.status == 1
            result["tx_hash"] = tx_hash.hex()
            result["block_number"] = receipt.blockNumber
            result["gas_used"] = receipt.gasUsed
            
            if result["success"]:
                print(f"✅ Audit logged on-chain!")
                print(f"   Block: {receipt.blockNumber}")
                print(f"   Gas used: {receipt.gasUsed}")
            else:
                result["error"] = "Transaction failed"
                
        except Exception as e:
            result["error"] = str(e)
            print(f"❌ Error logging audit: {e}")
        
        return result
    
    def get_audit(self, audit_hash: str) -> dict:
        """
        Retrieve an audit from the blockchain.
        
        Args:
            audit_hash: Hex string of the audit hash
            
        Returns:
            Dictionary with audit details or error
        """
        if self.simulation_mode:
            return {
                "success": False,
                "error": "Cannot retrieve audits in simulation mode"
            }
        
        if not self.contract:
            return {
                "success": False,
                "error": "Contract not initialized"
            }
        
        try:
            # Convert hex string to bytes32
            if audit_hash.startswith("0x"):
                hash_bytes = bytes.fromhex(audit_hash[2:])
            else:
                hash_bytes = bytes.fromhex(audit_hash)
            
            summary, auditor, timestamp = self.contract.functions.getAudit(hash_bytes).call()
            
            return {
                "success": True,
                "audit_hash": audit_hash,
                "summary": summary,
                "auditor": auditor,
                "timestamp": timestamp,
                "datetime": datetime.fromtimestamp(timestamp).isoformat()
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_audit_count(self) -> int:
        """Get the total number of audits logged on-chain."""
        if self.simulation_mode or not self.contract:
            return 0
        
        try:
            return self.contract.functions.getAuditCount().call()
        except:
            return 0
    
    def is_connected(self) -> bool:
        """Check if connected to the blockchain."""
        if self.simulation_mode:
            return True  # Simulation is always "connected"
        return self.web3 and self.web3.is_connected()


if __name__ == "__main__":
    # Test the on-chain agent
    from dotenv import load_dotenv
    load_dotenv()
    
    # Create in simulation mode by default
    agent = OnChainAgent(simulation_mode=True)
    
    # Sample audit data
    audit_data = {
        "timestamp": datetime.utcnow().isoformat(),
        "total_loans": 100,
        "critical_count": 5,
        "high_risk_count": 12,
        "total_principal_at_risk": 2500000,
        "critical_loans": [
            {"loan_id": "LN-2024-00001"},
            {"loan_id": "LN-2024-00015"},
            {"loan_id": "LN-2024-00023"}
        ]
    }
    
    result = agent.log_audit(audit_data)
    print(f"\nResult: {json.dumps(result, indent=2)}")
