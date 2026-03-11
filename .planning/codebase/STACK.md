# Technology Stack

**Analysis Date:** 2026-03-11

## Languages

**Primary:**
- Python 3.10.12+ - Core application, strategies, and connectors
- Cython 3.0.12+ - Performance-critical sections (`.pyx` files for trading core, order management, event system)
- C++ - Compiled extensions support via Cython
- JavaScript/TypeScript - Gateway middleware (separate service)

**Supporting:**
- YAML - Configuration files
- JSON - Data serialization, API responses

## Runtime

**Environment:**
- Python 3.10.12+ (CPython)
- Conda 3 (miniconda3:latest base image in Docker)

**Package Manager:**
- Conda (primary) - Environment and dependency management
- Pip - Additional packages and pip-only packages
- Lockfile: `setup/environment.yml`, `setup/pip_packages.txt`

## Frameworks

**Core Trading:**
- Hummingbot Framework - Proprietary strategy framework with legacy (`strategy_base.pyx`) and V2 (`strategy_v2_base.py`) implementations
- Strategy Types Supported:
  - Pure Market Making
  - Cross Exchange Market Making
  - Avellaneda Market Making
  - Arbitrage (AMM, Spot-Perpetual, Triangular)
  - Directional/RSI-based trading
  - Liquidity Mining
  - Funding Rate Arbitrage
  - TWAP execution

**Async & I/O:**
- aiohttp 3.8.5+ - Async HTTP client/server
- asyncio - Async event loop and utilities
- aioresponses 0.7.4 - HTTP mocking for tests
- async-timeout 4.0.2-4.x - Timeout management

**Data Processing:**
- pandas 2.3.2+ - Data analysis, candle processing
- pandas-ta 0.4.71b+ - Technical analysis indicators
- numpy 2.2.6+ - Numerical computing
- scipy 1.11.1+ - Scientific computing
- numba 0.61.2+ - JIT compilation for performance

**Technical Analysis:**
- TA-Lib 0.6.4+ - Technical indicators (Cython-wrapped)

**Database & ORM:**
- SQLAlchemy 1.4.49+ - ORM and SQL toolkit
- SQLite - Default local database (via SQLAlchemy)

**Configuration Management:**
- Pydantic 2.x+ - Data validation and settings management
- ruamel.yaml 0.2.5+ - YAML parsing with round-trip support
- python-dotenv - Environment variable loading

**Cryptography & Blockchain:**
- Web3.py (web3) - Ethereum/EVM blockchain interaction
- eth-account 0.13.0+ - Ethereum account management
- eth-keys - Ethereum key operations
- cryptography 41.0.2+ - Cryptographic primitives
- PyJWT 2.3.0+ - JWT token handling
- bip-utils - BIP32/39/44 cryptocurrency key derivation
- eip712-structs - EIP-712 typed data signing
- scalecodec - Polkadot scale codec
- xrpl-py 4.1.0 - XRP Ledger interaction
- injective-py 1.12+ - Injective Protocol interaction (pip-only)
- safe-pysha3 - SHA3 hashing

**Testing:**
- pytest 7.4.0+ - Test runner
- pytest-asyncio 0.16.0+ - Async test support
- aiounittest 1.4.2+ - Async unittest utilities
- coverage 7.2.7+ - Code coverage measurement
- aioresponses 0.7.4 - HTTP mocking

**Code Quality:**
- flake8 6.0.0+ - Linting
- autopep8 - Code formatting
- Black - Code formatting (configured in `pyproject.toml`, line length 120)
- isort 5.x+ - Import sorting (configured in `pyproject.toml`)
- pre-commit 3.3.3+ - Git hooks framework
- diff-cover 7.7.0+ - Coverage reporting

**Development Tools:**
- ptpython 3.0.25+ - Enhanced Python REPL
- prompt-toolkit 3.0.39+ - Terminal UI
- tabulate 0.9.0+ - Table formatting
- tqdm 4.67.1+ - Progress bars
- objgraph - Memory profiling
- psutil 5.9.5+ - System utilities

**Utilities:**
- requests 2.31.0+ - HTTP client (fallback for aiohttp)
- ujson 5.7.0+ - Fast JSON parsing
- urllib3 1.26.15-1.x - HTTP client library
- msgpack-python - Binary serialization
- bidict 0.22.1+ - Bidirectional dictionary
- cachetools 5.3.1+ - Caching utilities
- asyncssh 2.13.2+ - SSH/SFTP protocol
- aioprocessing 2.0.1+ - Async multiprocessing
- commlib-py 0.11.5 - Messaging library
- pyperclip 1.8.2+ - Clipboard access
- protobuf 4.23.3+ - Protocol buffers (for proto APIs)
- six 1.16.0+ - Python 2/3 compatibility

## Configuration

**Environment:**
- Configuration via YAML files in `conf/` directory
- Environment variables for gateway and system paths:
  - `GATEWAY_CONF_FOLDER` - Gateway configuration location
  - `GATEWAY_LOGS_FOLDER` - Gateway logs location
  - `GATEWAY_PASSPHRASE` - Gateway authentication
  - `DEV` - Development mode flag
  - `CONFIG_PASSWORD` - Password for strategy config encryption
  - `CONFIG_FILE_NAME` - Initial strategy/config file
  - `SCRIPT_CONFIG` - Script controller configuration
  - `INSTALLATION_TYPE` - Set to "docker" in Docker deployments

**Build:**
- `pyproject.toml` - Project metadata, pytest config, Black/isort settings
- `setup.py` - Package configuration with Cython compilation
- Line length: 120 characters (Black, flake8)
- Cython optimization: Enabled by default (can disable via `WITHOUT_CYTHON_OPTIMIZATIONS` env var)

## Platform Requirements

**Development:**
- Python 3.10.12+
- Conda environment
- Build tools: gcc, g++, Python development headers
- macOS: Xcode Command Line Tools
- Linux: build-essential package
- Cython >= 3.0.12
- numpy >= 2.2.6
- setuptools == 80.8.0

**Production (Docker):**
- Docker & Docker Compose
- Base image: `continuumio/miniconda3:latest`
- System dependencies: libusb-1.0, gcc, g++
- Two-stage Docker build (builder → release)
- Volume mounts for config, logs, data, certificates, scripts, controllers

**Storage:**
- SQLite database files (default)
- Configurable via `db_mode` in client config
- Data directory: `~/hummingbot/data/` (Docker) or configurable path

---

*Stack analysis: 2026-03-11*
