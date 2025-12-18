# Autonomous On-Chain Audit Agent

A multi-agent system for automated financial auditing with blockchain proof-of-work logging on Avalanche Fuji testnet.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     FastAPI (app.py)                        │
│                   POST /audit endpoint                      │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              LangGraph Workflow (workflow.py)               │
│                                                             │
│  ┌───────────┐    ┌───────────┐    ┌───────────────────┐   │
│  │  Analyst  │───▶│  Auditor  │───▶│    On-Chain       │   │
│  │  (NL2SQL) │    │  (Risk)   │    │    (Web3)         │   │
│  └───────────┘    └───────────┘    └───────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
                      │                         │
                      ▼                         ▼
              ┌──────────────┐         ┌──────────────────┐
              │   SQLite DB  │         │ Avalanche Fuji   │
              │ (loan_assets)│         │    Testnet       │
              └──────────────┘         └──────────────────┘
```

## 📁 Project Structure

```
aiNblock/
├── contracts/
│   └── AuditRegistry.sol    # Solidity smart contract
├── database/
│   ├── __init__.py
│   ├── models.py            # SQLAlchemy models
│   └── mock_data.py         # 100 loan records generator
├── agents/
│   ├── __init__.py
│   ├── analyst.py           # NL2SQL with Google Gemini
│   ├── auditor.py           # Risk analysis agent
│   ├── onchain.py           # Web3/Avalanche agent
│   └── workflow.py          # LangGraph orchestration
├── app.py                   # FastAPI entry point
├── requirements.txt
├── .env.example
└── README.md
```

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd aiNblock
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your values
# Required: GOOGLE_API_KEY (for NL2SQL)
# Optional: PRIVATE_KEY, CONTRACT_ADDRESS (for real blockchain)
```

### 3. Run the API

```bash
# Start the server
uvicorn app:app --reload

# Or run directly
python app.py
```

### 4. Test an Audit

```bash
# Using curl
curl -X POST http://localhost:8000/audit \
  -H "Content-Type: application/json" \
  -d '{"query": "Audit all high-interest loans for defaults"}'

# Or open http://localhost:8000/docs for Swagger UI
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GOOGLE_API_KEY` | Google Gemini API key for NL2SQL | Required |
| `WEB3_PROVIDER_URL` | Avalanche Fuji RPC URL | `https://api.avax-test.network/ext/bc/C/rpc` |
| `CHAIN_ID` | Blockchain chain ID | `43113` (Fuji) |
| `PRIVATE_KEY` | Wallet private key for signing | Optional |
| `CONTRACT_ADDRESS` | Deployed AuditRegistry address | Optional |
| `SIMULATION_MODE` | Skip real blockchain transactions | `true` |

### Simulation Mode

By default, the system runs in simulation mode (`SIMULATION_MODE=true`), which:
- ✅ Generates audit hashes
- ✅ Runs full risk analysis
- ❌ Does NOT send real blockchain transactions

To enable real blockchain transactions:
1. Deploy `AuditRegistry.sol` to Avalanche Fuji
2. Set `SIMULATION_MODE=false` in `.env`
3. Add your `PRIVATE_KEY` and `CONTRACT_ADDRESS`

## 📊 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/audit` | Trigger audit with natural language query |
| `GET` | `/audits/example` | Get example queries |
| `GET` | `/health` | Health check |
| `POST` | `/init` | Re-initialize mock data |
| `GET` | `/loans` | List loans with optional risk filter |
| `GET` | `/stats` | Portfolio statistics |

## 🎯 Example Queries

```
"Audit all high-interest loans for defaults"
"Find loans with DSCR below 1.0"
"Show me critical risk loans with 3+ missed payments"
"Analyze commercial loans with late payments"
"Find large loans over 1 million in default"
```

## ⚠️ Risk Flags

The Auditor Agent checks for:

| Flag | Condition | Severity |
|------|-----------|----------|
| Low DSCR | DSCR < 1.0 | CRITICAL |
| Marginal DSCR | DSCR < 1.2 | HIGH |
| Missed Payments | >= 3 consecutive | CRITICAL |
| Default Status | payment_status = 'default' | CRITICAL |
| Late 90+ | payment_status = 'late_90' | HIGH |
| High Interest | interest_rate > 15% | HIGH |

## 🔗 Smart Contract

Deploy `contracts/AuditRegistry.sol` using:
- [Remix IDE](https://remix.ethereum.org/)
- [Hardhat](https://hardhat.org/)

Contract functions:
- `logAudit(bytes32 hash, string summary)` - Log audit on-chain
- `getAudit(bytes32 hash)` - Retrieve audit details
- `auditExists(bytes32 hash)` - Check if audit exists
- `getAuditCount()` - Total audits logged

## 📜 License

MIT License
