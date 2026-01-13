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

## Implementation Steps

### Auto-Retry Setup

#### Step 1: Create IAM Trust Policy
```bash
cat << 'EOF' > /tmp/trust-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
```

#### Step 2: Create IAM Role
```bash
aws iam create-role \
  --role-name nrds_execution_retry_role \
  --assume-role-policy-document file:///tmp/trust-policy.json \
  --description "Role for NRDS execution retry Lambda"
```

#### Step 3: Create Lambda Permissions Policy
```bash
cat << 'EOF' > /tmp/lambda-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "states:DescribeExecution",
        "states:StartExecution"
      ],
      "Resource": "arn:aws:states:us-east-1:879381264451:*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:879381264451:*"
    }
  ]
}
EOF
```

#### Step 4: Attach Policy to Role
```bash
aws iam put-role-policy \
  --role-name nrds_execution_retry_role \
  --policy-name nrds_execution_retry_policy \
  --policy-document file:///tmp/lambda-policy.json
```

#### Step 5: Zip and Deploy Lambda
```bash
cd auto-retry
zip retry_lambda.zip retry_lambda.py

aws lambda create-function \
  --function-name nrds_execution_retry \
  --runtime python3.12 \
  --role arn:aws:iam::879381264451:role/nrds_execution_retry_role \
  --handler retry_lambda.lambda_handler \
  --zip-file fileb://retry_lambda.zip \
  --timeout 60 \
  --description "Auto-retry failed NRDS Step Functions executions"
```

#### Step 6: Create EventBridge Rule Pattern
```bash
cat << 'EOF' > /tmp/event-pattern.json
{
  "source": ["aws.states"],
  "detail-type": ["Step Functions Execution Status Change"],
  "detail": {
    "status": ["FAILED"],
    "stateMachineArn": ["arn:aws:states:us-east-1:879381264451:stateMachine:nrds_orchestration_prod"]
  }
}
EOF
```

#### Step 7: Create EventBridge Rule
```bash
aws events put-rule \
  --name nrds_execution_retry_rule \
  --event-pattern file:///tmp/event-pattern.json \
  --description "Trigger retry Lambda on NRDS Step Functions failures"
```

#### Step 8: Allow EventBridge to Invoke Lambda
```bash
aws lambda add-permission \
  --function-name nrds_execution_retry \
  --statement-id eventbridge-invoke \
  --action lambda:InvokeFunction \
  --principal events.amazonaws.com \
  --source-arn arn:aws:events:us-east-1:879381264451:rule/nrds_execution_retry_rule
```

#### Step 9: Add Lambda as Target for the Rule
```bash
aws events put-targets \
  --rule nrds_execution_retry_rule \
  --targets "Id"="1","Arn"="arn:aws:lambda:us-east-1:879381264451:function:nrds_execution_retry"
```

---

### Weekly Stats Setup

#### Step 1: Create SNS Topic
```bash
aws sns create-topic --name NRDS-Weekly-Stats-Report
```

#### Step 2: Subscribe Team Members
```bash
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:879381264451:NRDS-Weekly-Stats-Report \
  --protocol email \
  --notification-endpoint svemula1@ua.edu

aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:879381264451:NRDS-Weekly-Stats-Report \
  --protocol email \
  --notification-endpoint apatel54@UA.EDU
```

#### Step 3: Create IAM Role for Lambda
```bash
aws iam create-role \
  --role-name nrds_weekly_stats_role \
  --assume-role-policy-document file:///tmp/trust-policy.json \
  --description "Role for NRDS weekly stats Lambda"
```

#### Step 4: Create Lambda Permissions Policy
```bash
cat << 'EOF' > /tmp/weekly-stats-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "states:DescribeExecution",
        "states:ListExecutions"
      ],
      "Resource": "arn:aws:states:us-east-1:879381264451:*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::ciroh-devops-reporting",
        "arn:aws:s3:::ciroh-devops-reporting/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:us-east-1:879381264451:NRDS-Weekly-Stats-Report"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:879381264451:*"
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name nrds_weekly_stats_role \
  --policy-name nrds_weekly_stats_policy \
  --policy-document file:///tmp/weekly-stats-policy.json
```

#### Step 5: Deploy Lambda with Pandas Layer
```bash
cd weekly-stats
zip nrds_weekly_stats_lambda.zip nrds_weekly_stats_lambda.py

aws lambda create-function \
  --function-name nrds_weekly_stats \
  --runtime python3.12 \
  --role arn:aws:iam::879381264451:role/nrds_weekly_stats_role \
  --handler nrds_weekly_stats_lambda.lambda_handler \
  --zip-file fileb://nrds_weekly_stats_lambda.zip \
  --timeout 600 \
  --memory-size 2048 \
  --layers arn:aws:lambda:us-east-1:336392948345:layer:AWSSDKPandas-Python312:16 \
  --description "Weekly NRDS stats report via email"
```

#### Step 6: Create Scheduler IAM Role
```bash
cat << 'EOF' > /tmp/scheduler-trust-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "scheduler.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF

aws iam create-role \
  --role-name nrds_weekly_stats_scheduler_role \
  --assume-role-policy-document file:///tmp/scheduler-trust-policy.json \
  --description "Role for EventBridge Scheduler to invoke weekly stats Lambda"
```

#### Step 7: Attach Scheduler Policy
```bash
cat << 'EOF' > /tmp/scheduler-lambda-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "arn:aws:lambda:us-east-1:879381264451:function:nrds_weekly_stats"
    }
  ]
}
EOF

aws iam put-role-policy \
  --role-name nrds_weekly_stats_scheduler_role \
  --policy-name invoke_lambda_policy \
  --policy-document file:///tmp/scheduler-lambda-policy.json
```

#### Step 8: Create Weekly Schedule
```bash
aws scheduler create-schedule \
  --name nrds-weekly-stats-schedule \
  --schedule-expression "cron(0 8 ? * MON *)" \
  --schedule-expression-timezone "America/New_York" \
  --flexible-time-window '{"Mode":"OFF"}' \
  --target '{
    "Arn": "arn:aws:lambda:us-east-1:879381264451:function:nrds_weekly_stats",
    "RoleArn": "arn:aws:iam::879381264451:role/nrds_weekly_stats_scheduler_role",
    "Input": "{}"
  }' \
  --description "Send weekly NRDS stats report every Monday at 8 AM ET"
```

---

## S3 Inventory Integration

The weekly stats Lambda uses S3 Inventory stored in `ciroh-devops-reporting` bucket.

### How S3 Inventory Works
1. S3 generates daily inventory snapshot at ~1:00 AM UTC
2. Inventory stored as Parquet files with object metadata (key, size, storage_class)
3. Lambda reads `manifest.json` to find parquet file locations
4. Parses parquet files to compute stats

### Inventory Structure
```
ciroh-devops-reporting/
└── ciroh-community-ngen-datastream/
    └── ciroh-community-ngen-datastream-inventory/
        ├── 2026-01-12T01-00Z/
        │   └── manifest.json
        └── data/
            ├── 760af067-....parquet (30 MB)
            └── 570e8a0a-....parquet (42 MB)
```

### Performance Optimizations
| Optimization | Impact |
|--------------|--------|
| Read only 3 columns (`key`, `size`, `storage_class`) | 80% less memory |
| Use PyArrow lists directly (skip pandas DataFrame) | 50% faster |
| Heap-based top-10 tracking | O(n log k) vs O(n log n) |
| Process row-by-row without intermediate DataFrames | Lower memory footprint |
| Clear memory after each file | Prevent OOM |

**Results:**
- Processing time: ~16 seconds for 1.8M objects
- Memory usage: ~500 MB (down from 1.3 GB+)
- Complete data: 61.47 TB across 1,830,234 objects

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

## Update Lambda Code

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

---

## Testing

### Test Auto-Retry
```bash
# Create test event with a failed execution ARN
cat << 'EOF' > /tmp/test-event.json
{
  "source": "aws.states",
  "detail-type": "Step Functions Execution Status Change",
  "detail": {
    "executionArn": "arn:aws:states:us-east-1:879381264451:execution:nrds_orchestration_prod:<execution-id>",
    "stateMachineArn": "arn:aws:states:us-east-1:879381264451:stateMachine:nrds_orchestration_prod",
    "status": "FAILED"
  }
}
EOF

aws lambda invoke \
  --function-name nrds_execution_retry \
  --payload file:///tmp/test-event.json \
  --cli-binary-format raw-in-base64-out \
  /tmp/response.json && cat /tmp/response.json
```

### Test Weekly Stats
```bash
aws lambda invoke \
  --function-name nrds_weekly_stats \
  --payload '{}' \
  --cli-binary-format raw-in-base64-out \
  /tmp/response.json && cat /tmp/response.json
```
