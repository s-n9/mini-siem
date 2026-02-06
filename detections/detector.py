#!/usr/bin/env python3

import os
import sys
import time
import yaml
import logging
from datetime import datetime, timezone
from collections import defaultdict
from elasticsearch import Elasticsearch
from colorama import Fore, init

init(autoreset=True)

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("SIEM-Detector")


class MITREDetector:
    def __init__(self, es_host="http://elasticsearch:9200"):
        self.es = None
        self.rules = []
        self.alert_cache = defaultdict(list)
        self.es_host = es_host
        self.connect_elasticsearch()
        self.load_rules()

    def connect_elasticsearch(self):
        max_retries = 30
        retry_delay = 10

        for attempt in range(max_retries):
            try:
                self.es = Elasticsearch([self.es_host], request_timeout=30)
                if self.es.ping():
                    logger.info(f"{Fore.GREEN}✓ Connected to Elasticsearch")
                    self.setup_indices()
                    return
            except Exception as e:
                logger.warning(
                    f"Connection attempt {attempt + 1}/{max_retries} failed: {e}"
                )
                self.es = None
                time.sleep(retry_delay)

        logger.error(f"{Fore.RED}✗ Failed to connect to Elasticsearch")
        sys.exit(1)

    def setup_indices(self):
        alert_mapping = {
            "mappings": {
                "properties": {
                    "timestamp": {"type": "date"},
                    "rule_id": {"type": "keyword"},
                    "rule_name": {"type": "text"},
                    "severity": {"type": "keyword"},
                    "mitre_technique": {"type": "keyword"},
                    "mitre_tactic": {"type": "keyword"},
                    "description": {"type": "text"},
                    "matched_events": {"type": "integer"},
                    "source_ip": {"type": "ip"},
                    "destination_ip": {"type": "ip"},
                    "username": {"type": "keyword"},
                    "event_details": {"type": "object"},
                    "response_action": {"type": "keyword"},
                }
            }
        }

        if self.es is None:
            logger.error("cannot setup indices: Elasticsearch connection is None")
            return

        try:
            if not self.es.indices.exists(index="siem-alerts"):
                self.es.indices.create(index="siem-alerts", body=alert_mapping)
                logger.info(f"{Fore.GREEN}✓ Created siem-alerts index")
            else:
                logger.info(f"{Fore.GREEN}✓ siem-alerts index already exists")
        except Exception as e:
            logger.error(f"Error creating indices: {e}")

    def load_rules(self):
        try:
            with open("/app/detections/rules.yaml", "r") as f:
                data = yaml.safe_load(f)
                self.rules = data.get("rules", [])
            logger.info(f"{Fore.GREEN}✓ Loaded {len(self.rules)} detection rules")
        except Exception as e:
            logger.error(f"{Fore.RED}✗ Error loading rules: {e}")
            self.rules = []

    def check_condition(self, event, condition):
        field = condition.get("field")
        operator = condition.get("operator")
        value = condition.get("value")

        event_value = event.get("_source", {}).get(field)

        if event_value is None:
            return False

        elif operator == "equals":
            return str(event_value).lower() == str(value).lower()

        elif operator == "contains":
            return str(value).lower() in str(event_value).lower()

        elif operator == "contains_any":
            return any(str(v).lower() in str(event_value).lower() for v in value)

        elif operator == "in":
            return str(event_value).lower() in [str(v).lower() for v in value]

        elif operator == "greater_than":
            try:
                return float(event_value) > float(value)
            except (ValueError, TypeError):
                return False

        return False

    def check_rule(self, rule):
        detection = rule.get("detection_logic", {})
        event_type = detection.get("event_type")
        conditions = detection.get("conditions", [])
        aggregation = detection.get("aggregation")

        query = {
            "bool": {
                "must": [
                    {"term": {"event_type": event_type}},
                    {"range": {"@timestamp": {"gte": "now-5m"}}},
                ]
            }
        }

        if self.es is None:
            logger.error("Cannot check rule: Elasticsearch connection is None")
            return False

        try:
            response = self.es.search(
                index="security-events-*",
                body={"query": query, "size": 100},
                ignore_unavailable=True,
            )

            if not response or "hits" not in response:
                return False

            matching_events = []
            for hit in response["hits"]["hits"]:
                if all(self.check_condition(hit, cond) for cond in conditions):
                    matching_events.append(hit)

            if aggregation and matching_events:
                return self.check_aggregation(rule, matching_events, aggregation)
            elif matching_events and not aggregation:
                self.create_alert(rule, matching_events)
                return True

        except Exception as e:
            logger.error(f"Error checking rule {rule.get('id')}: {e}")

        return False

    def check_aggregation(self, rule, events, aggregation):
        agg_field = aggregation.get("field")
        threshold = aggregation.get("threshold", 5)

        field_counts = defaultdict(list)
        for event in events:
            field_value = event.get("_source", {}).get(agg_field)
            if field_value:
                field_counts[field_value].append(event)

        triggered = False
        for field_value, matching_events in field_counts.items():
            if len(matching_events) >= threshold:
                self.create_alert(rule, matching_events, {agg_field: field_value})
                triggered = True

        return triggered

    def create_alert(self, rule, events, extra_info=None):
        recent_alerts = self.alert_cache.get(rule["id"], [])
        cutoff_time = time.time() - 300
        recent_alerts = [a for a in recent_alerts if a > cutoff_time]

        if recent_alerts and len(recent_alerts) > 0:
            return

        first_event = events[0].get("_source", {})
        alert_id = f"{rule['id']}_{int(time.time())}"

        alert = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "alert_id": alert_id,
            "rule_id": rule["id"],
            "rule_name": rule["name"],
            "severity": rule["severity"],
            "mitre_technique": rule["mitre_technique"],
            "mitre_tactic": rule["mitre_tactic"],
            "description": rule["description"],
            "matched_events": len(events),
            "source_ip": first_event.get("source_ip"),
            "destination_ip": first_event.get("destination_ip"),
            "username": first_event.get("username"),
            "event_type": first_event.get("event_type"),
            "event_details": extra_info or {},
            "response_action": rule.get("response", {}).get("alert", "alert"),
        }

        if self.es is None:
            logger.error("Cannot create alert: Elasticsearch connection is None")
            return

        try:
            self.es.index(index="siem-alerts", body=alert)
            self.alert_cache[rule["id"]].append(time.time())

            severity_color = {
                "critical": Fore.RED,
                "high": Fore.YELLOW,
                "medium": Fore.CYAN,
                "low": Fore.WHITE,
            }.get(rule["severity"].lower(), Fore.WHITE)

            logger.warning(
                f"{severity_color}🚨 ALERT: {rule['name']} | "
                f"Severity: {rule['severity'].upper()} | "
                f"MITRE: {rule['mitre_technique']} | "
                f"Events: {len(events)}"
            )

        except Exception as e:
            logger.error(f"Error creating alert: {e}")

    def run(self):
        logger.info(f"{Fore.CYAN}{'='*60}")
        logger.info(f"{Fore.CYAN}Mini-SIEM Detection Engine Started")
        logger.info(f"{Fore.CYAN}Monitoring for MITRE ATT&CK techniques...")
        logger.info(f"{Fore.CYAN}{'='*60}\n")

        if self.es is None:
            logger.error(f"{Fore.RED}Cannot start: No Elasticsearch connection ")
            sys.exit(1)

        if not self.rules:
            logger.warning(f"{Fore.YELLOW}Warning: No detection rules loaded")

        check_interval = 30

        while True:
            try:
                if self.es is None or not self.es.ping():
                    logger.error(
                        f"{Fore.RED}Lost connection to Elasticsearch, reconnecting..."
                    )
                    self.connect_elasticsearch()
                    continue

                logger.info(
                    f"{Fore.GREEN}Checking {len(self.rules)} detection rules..."
                )

                for rule in self.rules:
                    try:
                        self.check_rule(rule)
                    except Exception as e:
                        logger.error(f"Error processing rule {rule.get('id')}: {e}")

                time.sleep(check_interval)

            except KeyboardInterrupt:
                logger.info(f"\n{Fore.YELLOW}Shutting down detection engine...")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                time.sleep(check_interval)


if __name__ == "__main__":
    detector = MITREDetector(
        os.getenv("ELASTICSEARCH_HOST", "http://elasticsearch:9200")
    )
    detector.run()
