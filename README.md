# Mini-SIEM

> **Personal Project** - A learning and demonstration project for security operations and threat detection

A lightweight Security Information and Event Management (SIEM) system built with Python, Elasticsearch, and Docker. Features real-time threat
detection based on MITRE ATT&CK with automated attack simulation.

## Features

- **10 MITRE ATT&CK Detection Rules** covering credential access, lateral movement, persistence
- **Attack Simulation** for testing and demonstration
- **ELK Stack Integration** (Elasticsearch, Logstash, Kibana)
- **Docker-Based Deployment** for easy setup

## Installation

```bash
git clone https://github.com/yourusername/mini-siem.git
cd mini-siem

# Installation Script
./start.sh

# Check health
./health_check.sh
```

## Usage

1. Open Kibana: http://localhost:5601
2. Navigate to **Stack Management** → **Data Views**
3. Create data view:
    **Security Events**
   - **Name**: Security Events
   - **Index pattern**: `security-events-*`
   - **Timestamp field**: `timestamp`
    **SIEM Alerts**
   - **Name**: SIEM Alerts
   - **Index pattern**: `siem-alerts`
   - **Timestamp field**: `timestamp`
4. Go to **Discover** and select **SIEM Alerts**

**Alert Details**
![Alert Details](public/mini-siem1.png)

**Visualization**
![Pie Visualization](public/mini-siem2.png)
