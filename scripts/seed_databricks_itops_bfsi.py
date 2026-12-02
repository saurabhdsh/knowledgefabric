#!/usr/bin/env python3
"""Seed workspace.itops_bfsi on Databricks for Weave BFSI ITOPS fabric demos.

Credentials via env (never commit tokens):
  DATABRICKS_HOST=dbc-xxxx.cloud.databricks.com
  DATABRICKS_HTTP_PATH=/sql/1.0/warehouses/<warehouse_id>
  DATABRICKS_TOKEN=<PAT with sql scope / All APIs>

Usage:
  export DATABRICKS_HOST=...
  export DATABRICKS_HTTP_PATH=...
  export DATABRICKS_TOKEN=...
  python scripts/seed_databricks_itops_bfsi.py
"""
from __future__ import annotations

import os
import random
import sys
from datetime import date, datetime, timedelta

from databricks import sql

HOST = os.environ.get("DATABRICKS_HOST", "").replace("https://", "").replace("http://", "").strip().strip("/")
HTTP_PATH = os.environ.get("DATABRICKS_HTTP_PATH", "").strip()
TOKEN = os.environ.get("DATABRICKS_TOKEN", "").strip()
SCHEMA = "workspace.itops_bfsi"

FIRST = [
    "Ava", "Noah", "Mia", "Liam", "Emma", "Olivia", "Ethan", "Sophia", "Lucas", "Isabella",
    "Mason", "Amelia", "Logan", "Harper", "James", "Evelyn", "Benjamin", "Charlotte", "Henry", "Luna",
    "Aryan", "Priya", "Rohan", "Ananya", "Vikram", "Neha", "Arjun", "Isha", "Kabir", "Meera",
]
LAST = [
    "Nguyen", "Patel", "Garcia", "Kim", "Johnson", "Williams", "Brown", "Davis", "Miller", "Wilson",
    "Sharma", "Singh", "Iyer", "Mehta", "Reddy", "Kapoor", "Nair", "Chopra", "Desai", "Joshi",
]

# Product / infrastructure vendors only — no IT services firms
VENDORS = [
    ("VND_TEMENOS", "Temenos", "Core Banking", "Platinum", "CTR-CBS-2024"),
    ("VND_FIS", "FIS", "Core Banking", "Platinum", "CTR-CORE-2023"),
    ("VND_FINASTRA", "Finastra", "Trade Finance", "Gold", "CTR-TRADE-2024"),
    ("VND_JACKHENRY", "Jack Henry", "Channel Banking", "Gold", "CTR-CHNL-2025"),
    ("VND_VISA", "Visa", "Cards / Payments", "Platinum", "CTR-CARD-VISA"),
    ("VND_MC", "Mastercard", "Cards / Payments", "Platinum", "CTR-CARD-MC"),
    ("VND_NPCI", "NPCI", "Payments Rails", "Platinum", "CTR-UPI-NPCI"),
    ("VND_SWIFT", "SWIFT", "Messaging / Settlement", "Platinum", "CTR-SWIFT"),
    ("VND_AWS", "Amazon Web Services", "Cloud Infrastructure", "Platinum", "CTR-AWS-2025"),
    ("VND_AZURE", "Microsoft Azure", "Cloud Infrastructure", "Platinum", "CTR-AZURE-2025"),
    ("VND_GCP", "Google Cloud", "Cloud Infrastructure", "Gold", "CTR-GCP-2024"),
    ("VND_PALO", "Palo Alto Networks", "Network Security", "Gold", "CTR-SEC-PAN"),
    ("VND_CRWD", "CrowdStrike", "Endpoint Security", "Gold", "CTR-SEC-CRWD"),
    ("VND_CF", "Cloudflare", "Edge / WAF", "Gold", "CTR-EDGE-CF"),
    ("VND_IBM", "IBM", "Middleware / MQ", "Gold", "CTR-MQ-IBM"),
    ("VND_CONFLUENT", "Confluent", "Streaming / Kafka", "Gold", "CTR-KAFKA"),
    ("VND_ORACLE", "Oracle", "Database Platform", "Platinum", "CTR-DB-ORCL"),
    ("VND_THALES", "Thales", "HSM / Cryptography", "Platinum", "CTR-HSM"),
    ("VND_F5", "F5 Networks", "ADC / Load Balancing", "Silver", "CTR-ADC-F5"),
    ("VND_DATADOG", "Datadog", "Observability", "Gold", "CTR-OBS-DD"),
]

BUSINESS_UNITS = [
    ("BU_RETAIL", "Retail Banking", "RTL", "APAC", "CC-1001", "High"),
    ("BU_CARDS", "Cards & Issuing", "CRD", "APAC", "CC-1002", "Critical"),
    ("BU_PAY", "Payments", "PAY", "Global", "CC-1003", "Critical"),
    ("BU_WEALTH", "Wealth Management", "WLT", "APAC", "CC-1004", "Medium"),
    ("BU_TREASURY", "Treasury", "TRS", "Global", "CC-1005", "High"),
    ("BU_CORP", "Corporate Banking", "CRP", "APAC", "CC-1006", "High"),
    ("BU_DIGITAL", "Digital Channels", "DIG", "APAC", "CC-1007", "Critical"),
    ("BU_RISK", "Risk & Compliance", "RSK", "Global", "CC-1008", "Critical"),
]

LOCATIONS = [
    ("LOC_MUM_DC", "Mumbai Primary DC", "DataCenter", "Mumbai", "IN", "APAC", "Asia/Kolkata", False),
    ("LOC_CHN_DR", "Chennai DR Site", "DRSite", "Chennai", "IN", "APAC", "Asia/Kolkata", True),
    ("LOC_SGP_DC", "Singapore Regional Hub", "DataCenter", "Singapore", "SG", "APAC", "Asia/Singapore", False),
    ("LOC_FRA_DC", "Frankfurt EU Hub", "DataCenter", "Frankfurt", "DE", "EMEA", "Europe/Berlin", False),
    ("LOC_AWS_AP", "AWS ap-south-1", "CloudRegion", "Mumbai", "IN", "APAC", "Asia/Kolkata", False),
    ("LOC_AZ_SEA", "Azure Southeast Asia", "CloudRegion", "Singapore", "SG", "APAC", "Asia/Singapore", False),
    ("LOC_BR_BKC", "BKC Branch Cluster", "Branch", "Mumbai", "IN", "APAC", "Asia/Kolkata", False),
    ("LOC_ATM_WEST", "West Region ATM Hub", "ATMHub", "Pune", "IN", "APAC", "Asia/Kolkata", False),
]

ASSIGNMENT_GROUPS = [
    ("GRP_NETOPS", "Network Operations", "BU_DIGITAL", "noc@bank.example", "Follow-the-sun"),
    ("GRP_CBS", "Core Banking Support", "BU_RETAIL", "cbs-ops@bank.example", "24x7"),
    ("GRP_CARDSW", "Card Switch Ops", "BU_CARDS", "card-switch@bank.example", "24x7"),
    ("GRP_PAYHUB", "Payments Hub Ops", "BU_PAY", "payments-ops@bank.example", "24x7"),
    ("GRP_CYBER", "CyberSOC", "BU_RISK", "cybersoc@bank.example", "24x7"),
    ("GRP_DBA", "Database Platform", "BU_DIGITAL", "dba@bank.example", "Business-hours+oncall"),
    ("GRP_CLOUD", "Cloud Platform", "BU_DIGITAL", "cloud@bank.example", "Follow-the-sun"),
    ("GRP_ATM", "ATM & Channel Ops", "BU_RETAIL", "atm-ops@bank.example", "24x7"),
    ("GRP_AML", "AML / KYC Ops", "BU_RISK", "aml-ops@bank.example", "Business-hours"),
    ("GRP_TRADE", "Trade & SWIFT Ops", "BU_CORP", "trade-ops@bank.example", "Business-hours+oncall"),
    ("GRP_SRE", "Site Reliability Engineering", "BU_DIGITAL", "sre@bank.example", "Follow-the-sun"),
    ("GRP_CHANGE", "Change Management", "BU_DIGITAL", "cab@bank.example", "Business-hours"),
    ("GRP_DESK", "Service Desk L1", "BU_DIGITAL", "servicedesk@bank.example", "24x7"),
    ("GRP_MOBILE", "Mobile Banking Ops", "BU_DIGITAL", "mobile-ops@bank.example", "24x7"),
]

ENVIRONMENTS = [
    ("ENV_PROD", "Production", "PROD", "Critical"),
    ("ENV_DR", "Disaster Recovery", "DR", "Critical"),
    ("ENV_UAT", "User Acceptance", "UAT", "Medium"),
    ("ENV_DEV", "Development", "DEV", "Low"),
]

SLAS = [
    ("SLA_P1", "P1 Critical Response", "P1", 15, 60, "24x7"),
    ("SLA_P2", "P2 High Response", "P2", 30, 240, "24x7"),
    ("SLA_P3", "P3 Medium Response", "P3", 120, 1440, "Business-hours"),
    ("SLA_P4", "P4 Low Response", "P4", 480, 4320, "Business-hours"),
]

SERVICES = [
    ("SVC_CBS", "Core Banking System", "CBS", "BU_RETAIL", "Critical", "Branch/API", "GRP_CBS", "SLA_P1"),
    ("SVC_IB", "Internet Banking", "IBANK", "BU_DIGITAL", "Critical", "Web", "GRP_MOBILE", "SLA_P1"),
    ("SVC_MB", "Mobile Banking App", "MBANK", "BU_DIGITAL", "Critical", "Mobile", "GRP_MOBILE", "SLA_P1"),
    ("SVC_UPI", "UPI / Payments Hub", "UPI", "BU_PAY", "Critical", "Payments", "GRP_PAYHUB", "SLA_P1"),
    ("SVC_IMPS", "IMPS Real-time Credits", "IMPS", "BU_PAY", "Critical", "Payments", "GRP_PAYHUB", "SLA_P1"),
    ("SVC_NEFT", "NEFT Clearing", "NEFT", "BU_PAY", "High", "Payments", "GRP_PAYHUB", "SLA_P2"),
    ("SVC_CARDAUTH", "Card Authorization Switch", "CARDSW", "BU_CARDS", "Critical", "Cards", "GRP_CARDSW", "SLA_P1"),
    ("SVC_ATM", "ATM Switch", "ATMSW", "BU_RETAIL", "Critical", "ATM", "GRP_ATM", "SLA_P1"),
    ("SVC_TRADE", "Trade Finance", "TRADE", "BU_CORP", "High", "Corporate", "GRP_TRADE", "SLA_P2"),
    ("SVC_SWIFT", "SWIFT Messaging", "SWIFT", "BU_CORP", "Critical", "Corporate", "GRP_TRADE", "SLA_P1"),
    ("SVC_AML", "AML / KYC Screening", "AML", "BU_RISK", "Critical", "Compliance", "GRP_AML", "SLA_P2"),
    ("SVC_FRAUD", "Fraud Detection Engine", "FRAUD", "BU_RISK", "Critical", "Risk", "GRP_CYBER", "SLA_P1"),
    ("SVC_WEALTH", "Wealth Portal", "WLTH", "BU_WEALTH", "Medium", "Web", "GRP_SRE", "SLA_P3"),
    ("SVC_TREASURY", "Treasury Management", "TRS", "BU_TREASURY", "High", "Corporate", "GRP_CBS", "SLA_P2"),
    ("SVC_CORPAPI", "Corporate Open Banking API", "CAPI", "BU_CORP", "High", "API", "GRP_SRE", "SLA_P2"),
    ("SVC_ONB", "Customer Onboarding", "ONB", "BU_RETAIL", "High", "Digital", "GRP_AML", "SLA_P2"),
    ("SVC_LDAP", "Identity & Access", "IAM", "BU_DIGITAL", "High", "Internal", "GRP_CYBER", "SLA_P2"),
    ("SVC_OBS", "Observability Platform", "OBS", "BU_DIGITAL", "Medium", "Internal", "GRP_SRE", "SLA_P3"),
]

APPLICATIONS = [
    ("APP_T24", "Temenos T24 Core", "T24", "SVC_CBS", "VND_TEMENOS", "Java/Oracle", "Tier0", "GRP_CBS"),
    ("APP_FINACLE_GL", "General Ledger Engine", "GL", "SVC_CBS", "VND_FIS", "Java/Oracle", "Tier0", "GRP_CBS"),
    ("APP_IB_PORTAL", "Internet Banking Portal", "IBP", "SVC_IB", "VND_JACKHENRY", "React/Java", "Tier1", "GRP_MOBILE"),
    ("APP_MB_IOS", "Mobile Banking iOS", "MBIOS", "SVC_MB", None, "Swift", "Tier1", "GRP_MOBILE"),
    ("APP_MB_AND", "Mobile Banking Android", "MBAND", "SVC_MB", None, "Kotlin", "Tier1", "GRP_MOBILE"),
    ("APP_UPI_HUB", "UPI Acquirer Hub", "UPIHUB", "SVC_UPI", "VND_NPCI", "Java/Kafka", "Tier0", "GRP_PAYHUB"),
    ("APP_IMPS_GW", "IMPS Gateway", "IMPSGW", "SVC_IMPS", "VND_NPCI", "Java", "Tier0", "GRP_PAYHUB"),
    ("APP_NEFT_BATCH", "NEFT Batch Processor", "NEFTB", "SVC_NEFT", "VND_FIS", "Java/Oracle", "Tier1", "GRP_PAYHUB"),
    ("APP_VISA_SW", "Visa Authorization Adapter", "VISASW", "SVC_CARDAUTH", "VND_VISA", "C++/MQ", "Tier0", "GRP_CARDSW"),
    ("APP_MC_SW", "Mastercard Auth Adapter", "MCSW", "SVC_CARDAUTH", "VND_MC", "C++/MQ", "Tier0", "GRP_CARDSW"),
    ("APP_HSM_CLIENT", "HSM Client Library", "HSMCL", "SVC_CARDAUTH", "VND_THALES", "C", "Tier0", "GRP_CARDSW"),
    ("APP_ATM_SW", "ATM Switch Controller", "ATMSW", "SVC_ATM", "VND_FIS", "Java", "Tier0", "GRP_ATM"),
    ("APP_TRADE_TF", "Trade Finance Suite", "TFS", "SVC_TRADE", "VND_FINASTRA", "Java", "Tier1", "GRP_TRADE"),
    ("APP_SWIFT_ALL", "SWIFT Alliance Gateway", "SAG", "SVC_SWIFT", "VND_SWIFT", "Java", "Tier0", "GRP_TRADE"),
    ("APP_AML_SCR", "AML Screening Engine", "AMLS", "SVC_AML", "VND_FIS", "Spark/Java", "Tier1", "GRP_AML"),
    ("APP_FRAUD_ML", "Fraud Scoring ML", "FRML", "SVC_FRAUD", "VND_AWS", "Python/SageMaker", "Tier1", "GRP_CYBER"),
    ("APP_WEALTH_UI", "Wealth Advisor UI", "WLUI", "SVC_WEALTH", None, "React", "Tier2", "GRP_SRE"),
    ("APP_TRS_OMS", "Treasury OMS", "TRSOMS", "SVC_TREASURY", "VND_FINASTRA", "Java", "Tier1", "GRP_CBS"),
    ("APP_CORP_API", "Corporate API Gateway", "CAPIGW", "SVC_CORPAPI", "VND_CF", "Kong/Lua", "Tier1", "GRP_SRE"),
    ("APP_ONB_WF", "Onboarding Workflow", "ONBWF", "SVC_ONB", None, "Camunda/Java", "Tier1", "GRP_AML"),
    ("APP_OKTA", "Workforce IAM", "IAM", "SVC_LDAP", "VND_AZURE", "SaaS", "Tier1", "GRP_CYBER"),
    ("APP_DD_AGENT", "Datadog Agent Fleet", "DDAGT", "SVC_OBS", "VND_DATADOG", "Go", "Tier2", "GRP_SRE"),
    ("APP_KAFKA_BUS", "Enterprise Event Bus", "KAFKA", "SVC_UPI", "VND_CONFLUENT", "Kafka", "Tier0", "GRP_PAYHUB"),
    ("APP_MQ_HUB", "IBM MQ Hub", "MQHUB", "SVC_CARDAUTH", "VND_IBM", "MQ", "Tier0", "GRP_CARDSW"),
    ("APP_ORCL_CBS", "CBS Oracle Cluster", "ORCLCBS", "SVC_CBS", "VND_ORACLE", "Oracle RAC", "Tier0", "GRP_DBA"),
    ("APP_WAF", "Edge WAF", "WAF", "SVC_IB", "VND_CF", "SaaS", "Tier1", "GRP_NETOPS"),
    ("APP_PAN_FW", "Perimeter Firewall", "PANFW", "SVC_LDAP", "VND_PALO", "Appliance", "Tier1", "GRP_NETOPS"),
    ("APP_EDR", "Endpoint Detection", "EDR", "SVC_LDAP", "VND_CRWD", "SaaS", "Tier1", "GRP_CYBER"),
    ("APP_F5_LTM", "F5 LTM Pools", "F5LTM", "SVC_IB", "VND_F5", "Appliance", "Tier1", "GRP_NETOPS"),
    ("APP_EOD_BATCH", "CBS End-of-Day Batch", "EOD", "SVC_CBS", "VND_TEMENOS", "Java/Control-M", "Tier0", "GRP_CBS"),
    ("APP_ATM_MON", "ATM Health Monitor", "ATMMON", "SVC_ATM", "VND_DATADOG", "Python", "Tier2", "GRP_ATM"),
    ("APP_PCI_TOKEN", "PCI Tokenization", "PCITOK", "SVC_CARDAUTH", "VND_THALES", "Java", "Tier0", "GRP_CARDSW"),
    ("APP_RBI_RPT", "Regulatory Reporting", "RBIRPT", "SVC_AML", "VND_ORACLE", "PL/SQL", "Tier1", "GRP_AML"),
    ("APP_MOB_BFF", "Mobile BFF API", "MBBFF", "SVC_MB", None, "Node.js", "Tier1", "GRP_MOBILE"),
    ("APP_RECON", "Payments Reconciliation", "RECON", "SVC_UPI", "VND_FIS", "Spark", "Tier1", "GRP_PAYHUB"),
    ("APP_DR_ORCH", "DR Orchestrator", "DRORCH", "SVC_CBS", "VND_AWS", "Python", "Tier1", "GRP_CLOUD"),
]

CI_CLASSES = [
    "Server", "Database", "KubernetesCluster", "MessageQueue", "APIGateway",
    "LoadBalancer", "ATM", "NetworkDevice", "HSM", "Storage", "Container",
]

COMPLIANCE = [
    ("CTL_SOX_CHG", "SOX Change Approval", "SOX", "Prod financial system changes require dual approval", "GRP_CHANGE"),
    ("CTL_PCI_CHG", "PCI-DSS Change Window", "PCI-DSS", "Cardholder data environment changes in approved windows only", "GRP_CARDSW"),
    ("CTL_RBI_CHG", "RBI Change Freeze Compliance", "RBI", "No high-risk prod changes during regulatory freeze", "GRP_CHANGE"),
    ("CTL_SOX_ACCESS", "SOX Privileged Access Review", "SOX", "Quarterly review of privileged CBS access", "GRP_CYBER"),
    ("CTL_PCI_HSM", "PCI HSM Key Ceremony", "PCI-DSS", "HSM key rotations dual-control logged", "GRP_CARDSW"),
    ("CTL_AML_RET", "AML Alert Retention", "AML/CFT", "Screening alerts retained per policy", "GRP_AML"),
]

INCIDENT_TEMPLATES = [
    ("P1", "Card switch authorization timeout", "Cards", "Authorization", "SVC_CARDAUTH", "GRP_CARDSW", "Cards", True),
    ("P1", "Core banking EOD batch delay", "Core Banking", "Batch", "SVC_CBS", "GRP_CBS", "Branch/API", True),
    ("P2", "UPI payments gateway error spike", "Payments", "UPI", "SVC_UPI", "GRP_PAYHUB", "Payments", False),
    ("P3", "AML screening queue backlog", "Compliance", "AML", "SVC_AML", "GRP_AML", "Compliance", False),
    ("P1", "ATM switch connectivity loss West region", "Channels", "ATM", "SVC_ATM", "GRP_ATM", "ATM", True),
    ("P2", "Mobile banking login latency elevated", "Digital", "Mobile", "SVC_MB", "GRP_MOBILE", "Mobile", False),
    ("P2", "SWIFT outgoing message queue stall", "Trade", "SWIFT", "SVC_SWIFT", "GRP_TRADE", "Corporate", False),
    ("P1", "Internet banking WAF block false positive surge", "Digital", "Web", "SVC_IB", "GRP_NETOPS", "Web", False),
    ("P2", "IMPS credit confirmation delays", "Payments", "IMPS", "SVC_IMPS", "GRP_PAYHUB", "Payments", False),
    ("P3", "Fraud engine model drift alerts", "Risk", "Fraud", "SVC_FRAUD", "GRP_CYBER", "Risk", False),
    ("P2", "Oracle CBS RAC node eviction", "Core Banking", "Database", "SVC_CBS", "GRP_DBA", "Branch/API", False),
    ("P3", "NEFT file submission retry storm", "Payments", "NEFT", "SVC_NEFT", "GRP_PAYHUB", "Payments", False),
    ("P4", "Wealth portal CSS CDN miss", "Digital", "Web", "SVC_WEALTH", "GRP_SRE", "Web", False),
    ("P2", "Corporate API gateway 5xx spike", "Corporate", "API", "SVC_CORPAPI", "GRP_SRE", "API", False),
    ("P1", "HSM crypto response timeout", "Cards", "HSM", "SVC_CARDAUTH", "GRP_CARDSW", "Cards", True),
    ("P3", "Certificate expiry warning IAM IdP", "Security", "IAM", "SVC_LDAP", "GRP_CYBER", "Internal", False),
    ("P2", "Kafka consumer lag on UPI topic", "Payments", "Streaming", "SVC_UPI", "GRP_PAYHUB", "Payments", False),
    ("P4", "Datadog agent CPU high on DR hosts", "Platform", "Observability", "SVC_OBS", "GRP_SRE", "Internal", False),
    ("P3", "Onboarding workflow task timeout", "Digital", "Onboarding", "SVC_ONB", "GRP_AML", "Digital", False),
    ("P2", "Trade finance LC creation failures", "Trade", "TF", "SVC_TRADE", "GRP_TRADE", "Corporate", False),
]

STATES_OPEN = ["New", "In Progress", "On Hold"]
STATES_CLOSED = ["Resolved", "Closed"]
CHANGE_TYPES = ["Standard", "Normal", "Emergency"]
CHANGE_STATES = ["Draft", "Assess", "Authorize", "Scheduled", "Implement", "Review", "Closed", "Cancelled"]
ALERT_SOURCES = ["Datadog", "Prometheus", "CloudWatch", "Azure Monitor", "Custom Switch Probe"]


def sql_str(value: str | None) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def sql_bool(value: bool) -> str:
    return "true" if value else "false"


def sql_ts(dt: datetime | None) -> str:
    if dt is None:
        return "NULL"
    return f"TIMESTAMP '{dt.strftime('%Y-%m-%d %H:%M:%S')}'"


def sql_date(d: date | None) -> str:
    if d is None:
        return "NULL"
    return f"DATE '{d.isoformat()}'"


def sql_num(value) -> str:
    if value is None:
        return "NULL"
    return str(value)


def ensure_env() -> None:
    missing = [k for k, v in {
        "DATABRICKS_HOST": HOST,
        "DATABRICKS_HTTP_PATH": HTTP_PATH,
        "DATABRICKS_TOKEN": TOKEN,
    }.items() if not v]
    if missing:
        raise SystemExit(f"Missing env: {', '.join(missing)}")


def run(cur, statement: str) -> None:
    cur.execute(statement)


def insert_rows(cur, table: str, columns: list[str], rows: list[list], batch_size: int = 80) -> None:
    if not rows:
        return
    col_list = ", ".join(columns)
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        values_sql = ",\n".join("(" + ", ".join(r) + ")" for r in batch)
        run(cur, f"INSERT INTO {SCHEMA}.{table} ({col_list}) VALUES {values_sql}")


def run_ddl(cur) -> None:
    ddl_path = os.path.join(os.path.dirname(__file__), "databricks_itops_bfsi.sql")
    with open(ddl_path, encoding="utf-8") as f:
        ddl = f.read()
    for chunk in ddl.split(";"):
        stmt = "\n".join(
            line for line in chunk.splitlines()
            if line.strip() and not line.strip().startswith("--")
        ).strip()
        if stmt:
            print(f"DDL: {stmt.splitlines()[0][:90]}...")
            run(cur, stmt)


def seed_main(cur) -> None:
    rng = random.Random(42)
    now = datetime.now().replace(microsecond=0)
    run_ddl(cur)

    insert_rows(cur, "business_units",
                ["bu_id", "bu_name", "bu_code", "region", "cost_center", "criticality"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e), sql_str(f)]
                 for a, b, c, d, e, f in BUSINESS_UNITS])

    insert_rows(cur, "locations",
                ["location_id", "location_name", "location_type", "city", "country", "region", "timezone", "is_dr_site"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e), sql_str(f), sql_str(g), sql_bool(h)]
                 for a, b, c, d, e, f, g, h in LOCATIONS])

    insert_rows(cur, "vendors",
                ["vendor_id", "vendor_name", "vendor_category", "support_tier", "contract_ref", "status"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e), sql_str("Active")]
                 for a, b, c, d, e in VENDORS])

    insert_rows(cur, "environments",
                ["env_id", "env_name", "env_code", "risk_level"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d)] for a, b, c, d in ENVIRONMENTS])

    insert_rows(cur, "slas",
                ["sla_id", "sla_name", "priority", "response_mins", "resolve_mins", "coverage_window"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_num(d), sql_num(e), sql_str(f)]
                 for a, b, c, d, e, f in SLAS])

    insert_rows(cur, "assignment_groups",
                ["group_id", "group_name", "bu_id", "manager_emp_id", "queue_email", "on_call_rota"],
                [[sql_str(gid), sql_str(name), sql_str(bu), "NULL", sql_str(email), sql_str(rota)]
                 for gid, name, bu, email, rota in ASSIGNMENT_GROUPS])

    insert_rows(cur, "compliance_controls",
                ["control_id", "control_name", "framework", "description", "owner_group_id"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e)]
                 for a, b, c, d, e in COMPLIANCE])

    insert_rows(cur, "business_services",
                ["service_id", "service_name", "service_code", "bu_id", "criticality", "channel",
                 "owner_group_id", "sla_id", "status"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e), sql_str(f),
                  sql_str(g), sql_str(h), sql_str("Operational")]
                 for a, b, c, d, e, f, g, h in SERVICES])

    insert_rows(cur, "applications",
                ["app_id", "app_name", "app_code", "service_id", "vendor_id", "tech_stack",
                 "tier", "owner_group_id", "status"],
                [[sql_str(a), sql_str(b), sql_str(c), sql_str(d), sql_str(e), sql_str(f),
                  sql_str(g), sql_str(h), sql_str("Active")]
                 for a, b, c, d, e, f, g, h in APPLICATIONS])

    # Employees (~100)
    roles = [
        ("Service Desk Analyst", "L1", "GRP_DESK"),
        ("Network Engineer", "L2", "GRP_NETOPS"),
        ("CBS Specialist", "L3", "GRP_CBS"),
        ("Card Switch Engineer", "L3", "GRP_CARDSW"),
        ("Payments SRE", "L3", "GRP_PAYHUB"),
        ("Cyber Analyst", "L2", "GRP_CYBER"),
        ("DBA", "L3", "GRP_DBA"),
        ("Cloud Engineer", "L2", "GRP_CLOUD"),
        ("ATM Ops Engineer", "L2", "GRP_ATM"),
        ("AML Ops Analyst", "L2", "GRP_AML"),
        ("Trade Ops Specialist", "L2", "GRP_TRADE"),
        ("SRE", "L3", "GRP_SRE"),
        ("Change Manager", "L3", "GRP_CHANGE"),
        ("Mobile Ops Engineer", "L2", "GRP_MOBILE"),
    ]
    emp_rows = []
    emp_ids = []
    group_managers: dict[str, str] = {}
    for i in range(1, 101):
        eid = f"EMP_{i:04d}"
        emp_ids.append(eid)
        role, level, gid = roles[(i - 1) % len(roles)]
        if gid not in group_managers:
            group_managers[gid] = eid
        loc = LOCATIONS[(i - 1) % len(LOCATIONS)][0]
        hire = date(2016, 1, 1) + timedelta(days=rng.randint(0, 3200))
        emp_rows.append([
            sql_str(eid), sql_str(f"E{10000 + i}"), sql_str(FIRST[(i - 1) % len(FIRST)]),
            sql_str(LAST[(i - 1) % len(LAST)]), sql_str(f"emp{i}@bank.example"),
            sql_str(role), sql_str(level), sql_str(gid), sql_str(loc),
            sql_date(hire), sql_str("Active"),
        ])
    insert_rows(cur, "employees",
                ["emp_id", "employee_number", "first_name", "last_name", "email", "role_title",
                 "support_level", "group_id", "location_id", "hire_date", "status"],
                emp_rows)

    # Patch managers onto assignment groups via recreate is heavy; store as separate update statements
    for gid, mid in group_managers.items():
        run(cur, f"UPDATE {SCHEMA}.assignment_groups SET manager_emp_id = {sql_str(mid)} WHERE group_id = {sql_str(gid)}")

    # CMDB CIs (~320)
    apps_by_svc = {}
    for app in APPLICATIONS:
        apps_by_svc.setdefault(app[3], []).append(app)

    ci_rows = []
    ci_ids = []
    ci_meta = []  # (ci_id, app_id, service_id, env_id, class)
    idx = 0
    for app in APPLICATIONS:
        app_id, _, _, service_id, vendor_id, *_ = app
        for env_id, env_name, env_code, _ in ENVIRONMENTS:
            if env_code == "DEV" and rng.random() < 0.35:
                continue
            if env_code == "UAT" and rng.random() < 0.2:
                continue
            n = 2 if env_code == "PROD" else 1
            for n_i in range(n):
                idx += 1
                ci_class = CI_CLASSES[(idx + hash(app_id)) % len(CI_CLASSES)]
                # Prefer realistic class for key apps
                if "ORCL" in app_id or "CBS" in app_id and "BATCH" not in app_id:
                    if rng.random() < 0.5:
                        ci_class = "Database"
                if "KAFKA" in app_id or "MQ" in app_id:
                    ci_class = "MessageQueue"
                if "HSM" in app_id:
                    ci_class = "HSM"
                if "ATM" in app_id and "SW" in app_id:
                    ci_class = "ATM" if env_code == "PROD" and n_i == 1 else "Server"
                if "API" in app_id or "GW" in app_id or "BFF" in app_id:
                    ci_class = "APIGateway"
                if "F5" in app_id or "WAF" in app_id or "PAN" in app_id:
                    ci_class = "LoadBalancer" if "F5" in app_id else "NetworkDevice"
                if "K8S" in app_id or env_code == "PROD" and rng.random() < 0.08:
                    if "MOB" in app_id or "BFF" in app_id:
                        ci_class = "KubernetesCluster"

                cid = f"CI_{idx:05d}"
                ci_ids.append(cid)
                loc = LOCATIONS[(idx) % len(LOCATIONS)][0]
                if env_code == "DR":
                    loc = "LOC_CHN_DR"
                hostname = f"{app[2].lower()}-{env_code.lower()}-{n_i + 1}"
                ip = f"10.{(idx // 250) % 200}.{(idx // 2) % 250}.{idx % 250}"
                crit = "Critical" if env_code in ("PROD", "DR") and APPLICATIONS.index(app) < 12 else "High"
                if env_code in ("UAT", "DEV"):
                    crit = "Medium"
                discovered = now - timedelta(days=rng.randint(0, 30), hours=rng.randint(0, 20))
                ci_rows.append([
                    sql_str(cid), sql_str(f"{app[1]} {env_code}-{n_i + 1}"), sql_str(ci_class),
                    sql_str(app_id), sql_str(env_id), sql_str(loc), sql_str(vendor_id),
                    sql_str(ip), sql_str(hostname), sql_str(crit), sql_str("In Use"),
                    sql_ts(discovered),
                ])
                ci_meta.append((cid, app_id, service_id, env_id, ci_class))
                if len(ci_rows) >= 360:
                    break
            if len(ci_rows) >= 360:
                break
        if len(ci_rows) >= 360:
            break

    insert_rows(cur, "cmdb_cis",
                ["ci_id", "ci_name", "ci_class", "app_id", "env_id", "location_id", "vendor_id",
                 "ip_address", "hostname", "criticality", "lifecycle_status", "last_discovered"],
                ci_rows)

    # CI relationships
    rel_rows = []
    prod_cis = [m for m in ci_meta if m[3] == "ENV_PROD"]
    for i, (cid, app_id, service_id, env_id, ci_class) in enumerate(prod_cis):
        # depends_on another CI in same service
        peers = [m for m in prod_cis if m[2] == service_id and m[0] != cid]
        if peers:
            child = peers[i % len(peers)][0]
            rel_type = "depends_on" if ci_class != "Database" else "runs_on"
            rel_rows.append([sql_str(f"REL_{len(rel_rows)+1:05d}"), sql_str(cid), sql_str(child), sql_str(rel_type)])
        if ci_class in ("Server", "Container", "KubernetesCluster"):
            dbs = [m for m in prod_cis if m[4] == "Database" and m[2] == service_id]
            if dbs:
                rel_rows.append([
                    sql_str(f"REL_{len(rel_rows)+1:05d}"), sql_str(cid), sql_str(dbs[0][0]), sql_str("backed_by")
                ])
    insert_rows(cur, "ci_relationships",
                ["rel_id", "parent_ci_id", "child_ci_id", "relationship_type"],
                rel_rows[:400])

    # Known errors + problems
    ke_rows = []
    problem_rows = []
    for i in range(1, 51):
        svc = SERVICES[(i - 1) % len(SERVICES)]
        ke_id = f"KE_{i:04d}"
        ke_rows.append([
            sql_str(ke_id), sql_str(f"KE{2024000 + i}"),
            sql_str(f"Known error: intermittent {svc[1]} timeout under peak"),
            sql_str("Restart consumer pool / scale pods; clear sticky sessions"),
            sql_str("Capacity uplift + connection pool tuning scheduled"),
            sql_str(rng.choice(["Published", "Published", "Retired"])),
            sql_str(svc[0]),
        ])
        opened = now - timedelta(days=rng.randint(30, 340))
        closed = opened + timedelta(days=rng.randint(10, 90)) if rng.random() < 0.55 else None
        problem_rows.append([
            sql_str(f"PRB_{i:04d}"), sql_str(f"PRB{2024000 + i}"),
            sql_str(f"Recurring {svc[1]} degradation"),
            sql_str(rng.choice([
                "Connection pool exhaustion under month-end load",
                "Vendor defect in switch firmware build",
                "Insufficient Kafka partition count",
                "Stale DNS cache after DR drill",
                "Batch job contention on shared Oracle tablespaces",
            ])),
            sql_str("Closed" if closed else rng.choice(["Root Cause Analysis", "Known Error", "Open"])),
            sql_str(rng.choice(["P2", "P3", "P3", "P4"])),
            sql_str(svc[0]),
            sql_str(svc[6]),
            sql_str(ke_id) if rng.random() < 0.7 else "NULL",
            sql_ts(opened),
            sql_ts(closed),
        ])
    insert_rows(cur, "known_errors",
                ["known_error_id", "ke_number", "short_description", "workaround", "permanent_fix", "status", "service_id"],
                ke_rows)
    insert_rows(cur, "problems",
                ["problem_id", "problem_number", "short_description", "root_cause", "status", "priority",
                 "service_id", "assignment_group_id", "known_error_id", "opened_at", "closed_at"],
                problem_rows)

    # Changes (~250) + tasks + releases
    change_rows = []
    change_task_rows = []
    release_rows = []
    change_ci_rows = []
    change_ids = []
    for i in range(1, 251):
        cid = f"CHG_{i:05d}"
        change_ids.append(cid)
        svc = SERVICES[(i * 3) % len(SERVICES)]
        ctype = CHANGE_TYPES[i % 3] if i % 11 else "Emergency"
        risk = "High" if ctype == "Emergency" or svc[4] == "Critical" else rng.choice(["Low", "Medium", "Medium", "High"])
        state = CHANGE_STATES[(i + 2) % len(CHANGE_STATES)]
        if i <= 8:
            state = "Closed"
            ctype = "Emergency" if i <= 3 else "Normal"
        planned_start = now - timedelta(days=rng.randint(2, 280), hours=rng.randint(0, 12))
        planned_end = planned_start + timedelta(hours=rng.randint(1, 8))
        actual_start = planned_start + timedelta(minutes=rng.randint(-20, 40)) if state in ("Implement", "Review", "Closed") else None
        actual_end = planned_end + timedelta(minutes=rng.randint(-30, 90)) if state in ("Review", "Closed") else None
        cab = ctype != "Standard"
        compliance = rng.choice(["SOX", "PCI-DSS", "RBI", "PCI-DSS", "SOX", None])
        if svc[0] in ("SVC_CARDAUTH", "SVC_ATM"):
            compliance = "PCI-DSS"
        change_rows.append([
            sql_str(cid), sql_str(f"CHG{202500000 + i}"),
            sql_str(f"{ctype} change: {svc[1]} capacity/config update #{i}"),
            sql_str(ctype), sql_str(risk), sql_str(state), sql_str(svc[0]), sql_str(svc[6]),
            sql_str(emp_ids[(i * 5) % len(emp_ids)]), sql_bool(cab),
            sql_ts(planned_start), sql_ts(planned_end), sql_ts(actual_start), sql_ts(actual_end),
            sql_str("Implement during approved window; monitor golden signals"),
            sql_str("Revert config / redeploy prior release artifact"),
            sql_str(compliance),
        ])
        for t_i, ttype in enumerate(["Implement", "Verify", "Backout"], start=1):
            change_task_rows.append([
                sql_str(f"CTASK_{i:05d}_{t_i}"), sql_str(cid), sql_str(f"CTASK{202500000 + i * 10 + t_i}"),
                sql_str(ttype), sql_str(rng.choice(["Open", "In Progress", "Closed"])),
                sql_str(emp_ids[(i + t_i) % len(emp_ids)]),
                sql_ts(planned_start + timedelta(hours=t_i - 1)),
                sql_ts(planned_start + timedelta(hours=t_i)),
                sql_str(f"{ttype} task for {svc[1]}"),
            ])
        if i % 3 == 0:
            release_rows.append([
                sql_str(f"REL_{i:05d}"), sql_str(f"REL{2025}{i:04d}"),
                sql_str(f"{svc[2]} Release Train {i // 3}"),
                sql_str(rng.choice(["Major", "Minor", "Patch"])),
                sql_str(rng.choice(["Planned", "Deployed", "Deployed", "Rolled Back"])),
                sql_str(svc[0]), sql_str(cid),
                sql_date(planned_start.date()),
                sql_date((actual_end or planned_end).date()) if state == "Closed" else "NULL",
            ])
        # link 1-3 prod CIs for service
        svc_cis = [m[0] for m in prod_cis if m[2] == svc[0]][:5]
        for ci in svc_cis[: max(1, i % 3)]:
            change_ci_rows.append([sql_str(cid), sql_str(ci), sql_str(rng.choice(["Update", "Restart", "Patch", "Scale"]))])

    insert_rows(cur, "changes",
                ["change_id", "change_number", "short_description", "change_type", "risk", "state",
                 "service_id", "assignment_group_id", "requested_by", "cab_required",
                 "planned_start", "planned_end", "actual_start", "actual_end",
                 "implementation_notes", "backout_plan", "compliance_tag"],
                change_rows)
    insert_rows(cur, "change_tasks",
                ["task_id", "change_id", "task_number", "task_type", "state", "assigned_to",
                 "planned_start", "planned_end", "description"],
                change_task_rows)
    insert_rows(cur, "releases",
                ["release_id", "release_number", "release_name", "release_type", "state",
                 "service_id", "change_id", "planned_date", "deployed_date"],
                release_rows)
    insert_rows(cur, "change_cis",
                ["change_id", "ci_id", "change_action"],
                change_ci_rows)

    # Service requests (~180)
    sr_types = ["Access Request", "VPN Access", "Certificate Renewal", "Firewall Rule", "DB Access", "Laptop Refresh"]
    sr_rows = []
    for i in range(1, 181):
        opened = now - timedelta(days=rng.randint(1, 200), hours=rng.randint(0, 20))
        closed = opened + timedelta(days=rng.randint(1, 14)) if rng.random() < 0.75 else None
        sr_rows.append([
            sql_str(f"REQ_{i:05d}"), sql_str(f"REQ{202500000 + i}"),
            sql_str(f"{sr_types[i % len(sr_types)]} for {FIRST[i % len(FIRST)]}"),
            sql_str(sr_types[i % len(sr_types)]),
            sql_str("Closed" if closed else rng.choice(["Open", "In Progress", "Pending Approval"])),
            sql_str(emp_ids[i % len(emp_ids)]),
            sql_str(ASSIGNMENT_GROUPS[i % len(ASSIGNMENT_GROUPS)][0]),
            sql_ts(opened), sql_ts(closed),
        ])
    insert_rows(cur, "service_requests",
                ["request_id", "request_number", "short_description", "request_type", "state",
                 "requested_for", "assignment_group_id", "opened_at", "closed_at"],
                sr_rows)

    # Incidents (~1400) with hero stories first
    hero_specs = [
        {
            "id": "INC_00001", "num": "INC202600001", "priority": "P1",
            "short": "P1 Card switch authorization timeout — Visa/MC auth path",
            "desc": "Authorization timeouts >3s on Visa and Mastercard adapters; POS and e-com declines rising.",
            "svc": "SVC_CARDAUTH", "grp": "GRP_CARDSW", "channel": "Cards", "major": True,
            "state": "Resolved", "opened_offset_h": 36, "resolve_h": 3,
            "problem": "PRB_0001", "change": "CHG_00001",
            "impact_count": 128400, "res_code": "Vendor Defect Workaround",
            "notes": "Thales HSM path degraded; failed over secondary HSM; traffic restored.",
        },
        {
            "id": "INC_00002", "num": "INC202600002", "priority": "P1",
            "short": "P1 Core banking EOD batch delay — hold for CAB",
            "desc": "EOD GL posting job overrun; branch interest accrual delayed past regulatory window.",
            "svc": "SVC_CBS", "grp": "GRP_CBS", "channel": "Branch/API", "major": True,
            "state": "Resolved", "opened_offset_h": 72, "resolve_h": 6,
            "problem": "PRB_0002", "change": "CHG_00002",
            "impact_count": 0, "res_code": "Capacity Increase",
            "notes": "Killed conflicting report job; re-ran EOD; CAB approved emergency tablespace add.",
        },
        {
            "id": "INC_00003", "num": "INC202600003", "priority": "P2",
            "short": "P2 UPI / payments gateway error spike after change",
            "desc": "UPI collect API 5xx spike correlated with overnight gateway config change; auto-linked rollback.",
            "svc": "SVC_UPI", "grp": "GRP_PAYHUB", "channel": "Payments", "major": False,
            "state": "Resolved", "opened_offset_h": 20, "resolve_h": 2,
            "problem": "PRB_0003", "change": "CHG_00003",
            "impact_count": 45200, "res_code": "Change Rollback",
            "notes": "Rolled back Confluent consumer max-poll change; lag cleared.",
        },
        {
            "id": "INC_00004", "num": "INC202600004", "priority": "P3",
            "short": "P3 AML screening queue backlog — capacity",
            "desc": "AML name-screening queue depth > threshold; onboarding SLAs at risk.",
            "svc": "SVC_AML", "grp": "GRP_AML", "channel": "Compliance", "major": False,
            "state": "In Progress", "opened_offset_h": 10, "resolve_h": None,
            "problem": "PRB_0004", "change": "CHG_00004",
            "impact_count": 860, "res_code": None,
            "notes": None,
        },
    ]

    incident_rows = []
    note_rows = []
    incident_ci_rows = []
    incident_svc_rows = []
    alert_rows = []
    alert_link_rows = []
    outage_rows = []
    bridge_rows = []
    breach_rows = []

    def add_incident(i: int, spec: dict | None = None):
        if spec:
            iid = spec["id"]
            priority = spec["priority"]
            short = spec["short"]
            desc = spec["desc"]
            svc_id = spec["svc"]
            grp = spec["grp"]
            channel = spec["channel"]
            major = spec["major"]
            state = spec["state"]
            opened = now - timedelta(hours=spec["opened_offset_h"])
            resolved = opened + timedelta(hours=spec["resolve_h"]) if spec["resolve_h"] else None
            closed = resolved + timedelta(hours=2) if resolved and state == "Resolved" else None
            problem_id = spec["problem"]
            change_id = spec["change"]
            impact_count = spec["impact_count"]
            res_code = spec["res_code"]
            res_notes = spec["notes"]
            category = "Major Incident" if major else "Service Degradation"
            subcategory = channel
        else:
            tmpl = INCIDENT_TEMPLATES[(i - 1) % len(INCIDENT_TEMPLATES)]
            priority, short_base, category, subcategory, svc_id, grp, channel, major_flag = tmpl
            # demote most majors
            major = major_flag and (i % 47 == 0)
            iid = f"INC_{i:05d}"
            short = f"{short_base} ({i})"
            desc = f"BFSI ITOPS incident affecting {short_base}. Synthetic demo record {i}."
            opened = now - timedelta(days=rng.randint(0, 360), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
            if rng.random() < 0.78:
                state = rng.choice(STATES_CLOSED)
                resolve_h = {"P1": rng.randint(1, 8), "P2": rng.randint(2, 24), "P3": rng.randint(4, 72), "P4": rng.randint(8, 120)}[priority]
                resolved = opened + timedelta(hours=resolve_h, minutes=rng.randint(0, 50))
                closed = resolved + timedelta(hours=rng.randint(1, 24)) if state == "Closed" else resolved
            else:
                state = rng.choice(STATES_OPEN)
                resolved = None
                closed = None
            problem_id = f"PRB_{(i % 50) + 1:04d}" if rng.random() < 0.18 else None
            change_id = change_ids[(i * 7) % len(change_ids)] if rng.random() < 0.22 else None
            impact_count = rng.randint(0, 80000) if priority in ("P1", "P2") else rng.randint(0, 2000)
            res_code = rng.choice(["Permanent Fix", "Workaround", "Change Rollback", "Vendor Patch", "Config Fix"]) if resolved else None
            res_notes = "Restored service; monitoring stable." if resolved else None

        assigned = emp_ids[(i * 3) % len(emp_ids)]
        resolved_by = emp_ids[(i * 5) % len(emp_ids)] if resolved else None
        urgency = {"P1": "1", "P2": "2", "P3": "3", "P4": "3"}[priority]
        impact = {"P1": "1", "P2": "2", "P3": "2", "P4": "3"}[priority]
        incident_rows.append([
            sql_str(iid), sql_str(spec["num"] if spec else f"INC{202500000 + i}"),
            sql_str(short), sql_str(desc), sql_str(priority), sql_str(urgency), sql_str(impact),
            sql_str(state), sql_str(category), sql_str(subcategory), sql_str(svc_id), sql_str(grp),
            sql_str(assigned), sql_ts(opened), sql_ts(resolved), sql_ts(closed),
            sql_str(resolved_by), sql_str(res_code), sql_str(res_notes),
            sql_str(problem_id), sql_str(change_id), sql_num(impact_count),
            sql_str(channel), sql_bool(major),
        ])

        # work notes
        note_count = 4 if major or (spec is not None) else rng.randint(1, 3)
        for ni in range(1, note_count + 1):
            nts = opened + timedelta(minutes=15 * ni)
            note_rows.append([
                sql_str(f"NOTE_{i:05d}_{ni}"), sql_str(iid), sql_ts(nts),
                sql_str(emp_ids[(i + ni) % len(emp_ids)]),
                sql_str(rng.choice(["Work Note", "Work Note", "Customer Communication", "Bridge Update"])),
                sql_str(f"Update {ni}: investigating {short[:60]}"),
            ])

        # CI / service links
        svc_cis = [m[0] for m in prod_cis if m[2] == svc_id] or [m[0] for m in prod_cis[:3]]
        for ci in svc_cis[: max(1, 1 + (i % 3))]:
            incident_ci_rows.append([sql_str(iid), sql_str(ci), sql_str(rng.choice(["Affected", "Suspect", "Caused"]))])
        incident_svc_rows.append([sql_str(iid), sql_str(svc_id), sql_str(priority)])
        # secondary impacted service occasionally
        if rng.random() < 0.15:
            other = SERVICES[(i + 5) % len(SERVICES)][0]
            if other != svc_id:
                incident_svc_rows.append([sql_str(iid), sql_str(other), sql_str("P3")])

        # alerts feeding incident
        a_count = 3 if major or spec else (2 if priority == "P1" else 1)
        for ai in range(1, a_count + 1):
            aid = f"ALT_{i:05d}_{ai}"
            fired = opened - timedelta(minutes=rng.randint(1, 25))
            cleared = resolved + timedelta(minutes=rng.randint(5, 40)) if resolved else None
            ci = svc_cis[(ai - 1) % len(svc_cis)]
            alert_name = f"Hero alert {ai}: {short[:40]}" if spec else f"{svc_id} alert {ai}: {short[:40]}"
            alert_rows.append([
                sql_str(aid), sql_str(rng.choice(ALERT_SOURCES)), sql_str(priority),
                sql_str(alert_name),
                sql_str(ci), sql_str(svc_id), sql_ts(fired), sql_ts(cleared),
                sql_str("Cleared" if cleared else "Firing"),
                sql_str(rng.choice(["latency_p99_ms", "error_rate", "queue_depth", "cpu_pct", "auth_timeout_pct"])),
                sql_num(round(rng.uniform(1, 99), 2)),
            ])
            alert_link_rows.append([sql_str(aid), sql_str(iid), sql_str(rng.choice(["Primary", "Correlated", "Secondary"]))])

        # outages + MIM for majors / heroes
        if major or (spec and spec.get("major")):
            outage_id = f"OUT_{i:05d}"
            ended = resolved
            outage_rows.append([
                sql_str(outage_id), sql_str(f"OUT{202500000 + i}"),
                sql_str(short), sql_str(svc_id), sql_str(iid), sql_str(priority),
                sql_ts(opened), sql_ts(ended), sql_str(channel), sql_num(impact_count),
                sql_str(res_notes or "Under investigation"),
                sql_str("Resolved" if ended else "Active"),
            ])
            bridge_rows.append([
                sql_str(f"BRG_{i:05d}"), sql_str(iid),
                sql_str(f"MIM Bridge — {short[:50]}"),
                sql_ts(opened + timedelta(minutes=10)),
                sql_ts(resolved) if resolved else "NULL",
                sql_str(emp_ids[i % len(emp_ids)]),
                sql_str(f"https://bridge.bank.example/{iid.lower()}"),
                sql_str("Closed" if resolved else "Open"),
            ])

        # SLA breaches (~12%)
        if rng.random() < (0.35 if priority == "P1" else 0.12) and resolved:
            sla = {"P1": "SLA_P1", "P2": "SLA_P2", "P3": "SLA_P3", "P4": "SLA_P4"}[priority]
            target = {"P1": 60, "P2": 240, "P3": 1440, "P4": 4320}[priority]
            actual = int((resolved - opened).total_seconds() // 60)
            if actual > target or priority == "P1" and rng.random() < 0.5:
                actual = max(actual, target + rng.randint(10, 180))
                breach_rows.append([
                    sql_str(f"BRCH_{i:05d}"), sql_str(sla), sql_str(iid),
                    sql_str(rng.choice(["Resolution", "Response"])),
                    sql_ts(opened + timedelta(minutes=target + 5)),
                    sql_num(target), sql_num(actual),
                ])

        return iid

    # seed heroes first (ids 1-4), then remaining up to 1400
    for hi, spec in enumerate(hero_specs, start=1):
        add_incident(hi, spec)

    for i in range(5, 1401):
        add_incident(i)

    # Extra noise alerts not tied to incidents (~700)
    extra_alert_start = 1401
    for i in range(extra_alert_start, extra_alert_start + 700):
        svc = SERVICES[i % len(SERVICES)]
        svc_cis = [m[0] for m in prod_cis if m[2] == svc[0]] or ci_ids[:1]
        fired = now - timedelta(days=rng.randint(0, 120), hours=rng.randint(0, 23))
        cleared = fired + timedelta(minutes=rng.randint(5, 180)) if rng.random() < 0.85 else None
        alert_rows.append([
            sql_str(f"ALT_X_{i:05d}"), sql_str(rng.choice(ALERT_SOURCES)),
            sql_str(rng.choice(["P3", "P4", "P2", "P3"])),
            sql_str(f"Uncorrelated probe: {svc[1]}"),
            sql_str(svc_cis[i % len(svc_cis)]), sql_str(svc[0]),
            sql_ts(fired), sql_ts(cleared),
            sql_str("Cleared" if cleared else "Firing"),
            sql_str(rng.choice(["cpu_pct", "mem_pct", "disk_pct", "latency_p95_ms"])),
            sql_num(round(rng.uniform(5, 95), 2)),
        ])

    print("Inserting incidents and related facts...")
    insert_rows(cur, "incidents",
                ["incident_id", "incident_number", "short_description", "description", "priority",
                 "urgency", "impact", "state", "category", "subcategory", "service_id",
                 "assignment_group_id", "assigned_to", "opened_at", "resolved_at", "closed_at",
                 "resolved_by", "resolution_code", "resolution_notes", "problem_id", "change_id",
                 "customer_impact_count", "channel", "is_major"],
                incident_rows, batch_size=50)
    insert_rows(cur, "incident_work_notes",
                ["note_id", "incident_id", "note_ts", "author_emp_id", "note_type", "note_text"],
                note_rows, batch_size=80)
    insert_rows(cur, "incident_cis", ["incident_id", "ci_id", "link_role"], incident_ci_rows, batch_size=100)
    insert_rows(cur, "incident_services", ["incident_id", "service_id", "impact_level"], incident_svc_rows, batch_size=100)
    insert_rows(cur, "monitoring_alerts",
                ["alert_id", "alert_source", "severity", "alert_name", "ci_id", "service_id",
                 "fired_at", "cleared_at", "status", "metric_name", "metric_value"],
                alert_rows, batch_size=80)
    insert_rows(cur, "alert_to_incident",
                ["alert_id", "incident_id", "correlation_type"],
                alert_link_rows, batch_size=100)
    insert_rows(cur, "outages",
                ["outage_id", "outage_number", "title", "service_id", "incident_id", "severity",
                 "started_at", "ended_at", "channel", "customers_impacted", "root_cause_summary", "status"],
                outage_rows)
    insert_rows(cur, "major_incident_bridges",
                ["bridge_id", "incident_id", "bridge_name", "opened_at", "closed_at",
                 "facilitator_emp_id", "bridge_url", "status"],
                bridge_rows)
    insert_rows(cur, "sla_breaches",
                ["breach_id", "sla_id", "incident_id", "breach_type", "breached_at", "target_mins", "actual_mins"],
                breach_rows)

    tables = [
        "business_units", "locations", "vendors", "assignment_groups", "employees",
        "environments", "business_services", "applications", "cmdb_cis", "ci_relationships",
        "slas", "compliance_controls", "incidents", "incident_work_notes", "problems",
        "known_errors", "changes", "change_tasks", "releases", "service_requests",
        "monitoring_alerts", "outages", "major_incident_bridges", "sla_breaches",
        "incident_cis", "incident_services", "change_cis", "alert_to_incident",
    ]
    print("\nRow counts:")
    for table in tables:
        cur.execute(f"SELECT COUNT(*) FROM {SCHEMA}.{table}")
        try:
            print(f"  {table}: {cur.fetchone()[0]}")
        except TypeError as exc:
            # Some local pyarrow builds are incompatible with databricks-sql fetchone().
            print(f"  {table}: (inserted; count fetch skipped: {exc})")



def main() -> int:
    ensure_env()
    print(f"Connecting to {HOST} {HTTP_PATH}")
    with sql.connect(server_hostname=HOST, http_path=HTTP_PATH, access_token=TOKEN) as conn:
        with conn.cursor() as cur:
            seed_main(cur)
    print("\nDone. Use Weave Create Knowledge → Databricks with:")
    print(f"  server_hostname = {HOST}")
    print(f"  warehouse_id / http_path = {HTTP_PATH}")
    print("  catalog = workspace")
    print("  schema  = itops_bfsi")
    print("  suggested tables = incidents, business_services, cmdb_cis, changes, monitoring_alerts, outages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
