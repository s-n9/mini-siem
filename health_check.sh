#!/bin/bash

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

PASSED=0
FAILED=0

echo -e "${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║         Mini-SIEM Health Check v1.0            ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════╝${NC}"
echo ""

check_container() {
    local container_name=$1
    echo -n "Container: $container_name... "

    if docker ps | grep -q "$container_name"; then
        echo -e "${GREEN}✓ Running${NC}"
        ((PASSED++))
    else
        echo -e "${RED}✗ Not running${NC}"
        ((FAILED++))
    fi
}

echo -e "${YELLOW}[1] Container Status${NC}"
check_container "elasticsearch"
check_container "kibana"
check_container "logstash"
check_container "siem-detector"
check_container "attack-simulator"

echo -e "\n${YELLOW}[2] Elasticsearch${NC}"
echo -n "API... "
if curl -s http://localhost:9200 > /dev/null; then
    echo -e "${GREEN}✓ Reachable${NC}"
    ((PASSED++))
else
    echo -e "${RED}✗ Unreachable${NC}"
    ((FAILED++))
fi

echo -e "\n${YELLOW}[3] Kibana${NC}"
echo -n "API... "
if curl -s http://localhost:5601/api/status > /dev/null; then
    echo -e "${GREEN}✓ Reachable${NC}"
    ((PASSED++))
else
    echo -e "${RED}✗ Unreachable${NC}"
    ((FAILED++))
fi

echo -e "\n${BLUE}╔════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                  Summary                       ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════╝${NC}"
echo -e "\nPassed: ${GREEN}$PASSED${NC}"
echo -e "Failed: ${RED}$FAILED${NC}"

if [ $FAILED -eq 0 ]; then
    echo -e "\n${GREEN}All systems operational${NC}"
else
    echo -e "\n${YELLOW}Some checks failed${NC}"
fi
