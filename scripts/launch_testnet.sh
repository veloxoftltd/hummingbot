#!/usr/bin/env bash
#
# Launch Testnet - Start Hummingbot with RegimeFlexV1 configs
#
# Usage:
#   ./scripts/launch_testnet.sh
#
# Prerequisites:
#   1. Run: python scripts/testnet_runner.py (generates YAML configs)
#   2. Set environment variables:
#      - BINANCE_TESTNET_API_KEY
#      - BINANCE_TESTNET_API_SECRET
#
# Per VAL-04:
#   - 5 bots on LINK, ADA, DOT, XRP, DOGE
#   - $1,000 per bot
#   - 2 weeks minimum, 50+ trades target
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
CONFIG_DIR="${PROJECT_ROOT}/conf/controllers"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "======================================"
echo "  RegimeFlexV1 Testnet Launcher"
echo "======================================"

# Check for config files
CONFIG_FILES=$(ls "${CONFIG_DIR}"/regime_flex_v1_*.yml 2>/dev/null || true)
if [ -z "$CONFIG_FILES" ]; then
    echo -e "${RED}ERROR: No config files found in ${CONFIG_DIR}${NC}"
    echo ""
    echo "Run testnet_runner.py first to generate configs:"
    echo "  python scripts/testnet_runner.py"
    exit 1
fi

# List configs
echo ""
echo "Config files found:"
for f in ${CONFIG_FILES}; do
    echo "  - $(basename "$f")"
done

# Check environment variables
echo ""
if [ -z "$BINANCE_TESTNET_API_KEY" ] || [ -z "$BINANCE_TESTNET_API_SECRET" ]; then
    echo -e "${YELLOW}WARNING: Testnet API keys not set${NC}"
    echo ""
    echo "Required environment variables:"
    echo "  export BINANCE_TESTNET_API_KEY='your_key'"
    echo "  export BINANCE_TESTNET_API_SECRET='your_secret'"
    echo ""
    echo "Get keys at: https://testnet.binancefuture.com"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo -e "${GREEN}Testnet API keys: Set${NC}"
fi

# Build controllers_config string
CONTROLLERS_CONFIG=""
for f in ${CONFIG_FILES}; do
    if [ -n "$CONTROLLERS_CONFIG" ]; then
        CONTROLLERS_CONFIG="${CONTROLLERS_CONFIG},"
    fi
    CONTROLLERS_CONFIG="${CONTROLLERS_CONFIG}$(basename "$f")"
done

echo ""
echo "Controllers config: ${CONTROLLERS_CONFIG}"
echo ""
echo "======================================"
echo "  Starting Hummingbot"
echo "======================================"
echo ""
echo "In Hummingbot CLI, run:"
echo "  start --script v2_with_controllers.py"
echo ""
echo "When prompted for controllers_config, enter:"
echo "  ${CONTROLLERS_CONFIG}"
echo ""
echo "Press Enter to start Hummingbot..."
read

# Change to project root and start Hummingbot
cd "$PROJECT_ROOT"

# Check for conda environment
if command -v conda &> /dev/null; then
    echo "Activating hummingbot conda environment..."
    eval "$(conda shell.bash hook)"
    conda activate hummingbot 2>/dev/null || echo "Note: hummingbot conda env not found, using current environment"
fi

# Start Hummingbot
if [ -f "./start" ]; then
    echo "Starting Hummingbot..."
    ./start
elif [ -f "./bin/hummingbot.py" ]; then
    python ./bin/hummingbot.py
else
    echo -e "${RED}ERROR: Cannot find Hummingbot start script${NC}"
    echo "Expected: ./start or ./bin/hummingbot.py"
    exit 1
fi
