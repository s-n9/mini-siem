#!/bin/bash

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║        Mini-SIEM Initialization Script         ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════╝${NC}"
echo ""

echo -e "${YELLOW}[1/6]${NC} Checking Docker installation..."
if ! command -v docker &> /dev/null; then
    echo -e "${RED}✗ Docker not installed${NC}"
    exit 1
fi

if ! docker info &> /dev/null; then
    echo -e "${RED}✗ Docker daemon not running${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker is running${NC}"

echo -e "${YELLOW}[2/6]${NC} Checking Docker Compose..."
if ! command -v docker-compose &> /dev/null && ! docker compose version &> /dev/null; then
    echo -e "${RED}✗ Docker Compose not installed${NC}"
    exit 1
fi
echo -e "${GREEN}✓ Docker Compose available"

echo -e "${YELLOW}[3/6]${NC} Creating directories..."
mkdir -p logs
touch logs/security_events.json logs/alerts.json
echo -e "${GREEN}✓ Directories created"

echo -e "${YELLOW}[4/6]${NC} Checking system resources..."
AVAILABLE_MEMORY=$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0)
if [ "$AVAILABLE_MEMORY" -lt 4000000000 ]; then
    echo -e "${YELLOW}⚠ Warning: Less than 4GB RAM available${NC}"
else
    echo -e "${GREEN}✓ Sufficient memory${NC}"
fi

echo -e "${YELLOW}[5/6]${NC} Starting SIEM services..."
if command -v docker-compose &> /dev/null; then
    docker-compose up -d
else
    docker compose up -d
fi

echo -e "${GREEN}✓ Services started${NC}"

echo -e "${YELLOW}[6/6]${NC} Waiting for services..."
echo -e "${BLUE}Checking Elasticsearch...${NC}"

MAX_RETRIES=30
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if curl -s http://localhost:9200/_cluster/health &> /dev/null; then
        echo -e "${GREEN}✓ Elasticserach ready${NC}"
        break
    fi
    RETRY_COUNT=$((RETRY_COUNT + 1))
    echo -n "."
    sleep 2
done

if [ $RETRY_COUNT -eq $MAX_RETRIES ]; then
    echo -e "\n${RED}✗ Elasticsearch failed to start${NC}"
    exit 1
fi

echo -e "${BLUE}Checking Kibana...${NC}"
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]; do
    if curl -s http://localhost:5601/api/status &> /dev/null; then
        echo -e "${GREEN}✓ Kibana ready${NC}"
        break
    fi
    RETRY_COUNT=$((RETRY_COUNT + 1))
    echo -n "."
    sleep 2
done
        
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           SIEM Successfully Started!           ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}Access Points:${NC}"
echo -e "   Kibana:        ${GREEN}http://localhost:5601${NC}"
echo -e "   Elasticsearch: ${GREEN}http://localhost:9200${NC}"
echo ""
echo -e "${BLUE}Next Steps:${NC}"
echo -e "   1. Open Kibana at http://localhost:5601"
echo -e "   2. Create index pattern: ${YELLOW}siem-alerts*${NC}"
echo -e "   3. Create index pattern: ${YELLOW}security-events-*${NC}"
echo -e "   4. Watch alerts appear!"
echo ""
