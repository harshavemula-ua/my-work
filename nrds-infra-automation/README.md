# NRDS Infrastructure Automation

**Date:** January 13, 2026
**Author:** Sai Vemula

---

## Overview

This folder contains automation scripts and documentation for the NextGen Research DataStream (NRDS) infrastructure.

## Components

### 1. Auto-Retry (`auto-retry/`)
Automatically restarts failed Step Functions executions.

- **Lambda:** `nrds_execution_retry`
- **Trigger:** EventBridge Rule on Step Functions failure
- **Max Retries:** 2

### 2. Weekly Stats (`weekly-stats/`)
Generates comprehensive weekly stats report via email.

- **Lambda:** `nrds_weekly_stats`
- **Schedule:** Every Monday at 8:00 AM ET
- **Email:** SNS Topic `NRDS-Weekly-Stats-Report`

---

## Architecture

### Auto-Retry Flow
```
Step Functions (FAILED) --> EventBridge Rule --> Lambda --> New Execution
```

### Weekly Stats Flow
```
EventBridge Scheduler (Monday 8 AM ET)
    |
    v
Lambda (nrds_weekly_stats)
    |
    +-- S3 Inventory (Parquet) --> Storage stats
    +-- Step Functions API --> Execution stats
    |
    v
SNS Topic --> Email to team
```

---

## AWS Resources

### IAM Roles
| Role | Purpose |
|------|---------|
| `nrds_execution_retry_role` | Lambda role for auto-retry |
| `nrds_weekly_stats_role` | Lambda role for weekly stats |
| `nrds_weekly_stats_scheduler_role` | EventBridge Scheduler role |

### Lambda Functions
| Function | Memory | Timeout | Layer |
|----------|--------|---------|-------|
| `nrds_execution_retry` | 128 MB | 60s | - |
| `nrds_weekly_stats` | 2048 MB | 600s | AWSSDKPandas-Python312 |

### EventBridge
| Resource | Type | Purpose |
|----------|------|---------|
| `nrds_execution_retry_rule` | Rule | Trigger on Step Functions failure |
| `nrds-weekly-stats-schedule` | Schedule | Monday 8 AM ET |

### SNS Topics
| Topic | Subscribers |
|-------|-------------|
| `NRDS-Weekly-Stats-Report` | svemula1@ua.edu, apatel54@UA.EDU |

---

## ARNs Reference

```
# Lambda Functions
arn:aws:lambda:us-east-1:879381264451:function:nrds_execution_retry
arn:aws:lambda:us-east-1:879381264451:function:nrds_weekly_stats

# IAM Roles
arn:aws:iam::879381264451:role/nrds_execution_retry_role
arn:aws:iam::879381264451:role/nrds_weekly_stats_role
arn:aws:iam::879381264451:role/nrds_weekly_stats_scheduler_role

# EventBridge
arn:aws:events:us-east-1:879381264451:rule/nrds_execution_retry_rule
arn:aws:scheduler:us-east-1:879381264451:schedule/default/nrds-weekly-stats-schedule

# SNS Topic
arn:aws:sns:us-east-1:879381264451:NRDS-Weekly-Stats-Report
```

---

## Weekly Report Sample

```
================================================================================
                    NRDS WEEKLY STATS REPORT
================================================================================

S3 BUCKET: ciroh-community-ngen-datastream

STORAGE SUMMARY:
  Total Size:     61.4734 TB (62,948.8 GB)
  Total Objects:  1,830,234

BY MODEL:
  CFE_NOM:      8.33 TB  (404,720 objects)
  LSTM:         0.10 TB  (20,478 objects)

STEP FUNCTIONS (Last 7 Days):
  Total Executions:    4,671
  Succeeded:           4,670
  Failed:              1
  Success Rate:        99.98%
================================================================================
```

---

## Deployment Commands

### Auto-Retry Lambda
```bash
cd auto-retry
zip retry_lambda.zip retry_lambda.py
aws lambda update-function-code \
  --function-name nrds_execution_retry \
  --zip-file fileb://retry_lambda.zip
```

### Weekly Stats Lambda
```bash
cd weekly-stats
zip nrds_weekly_stats_lambda.zip nrds_weekly_stats_lambda.py
aws lambda update-function-code \
  --function-name nrds_weekly_stats \
  --zip-file fileb://nrds_weekly_stats_lambda.zip
```
