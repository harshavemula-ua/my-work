import json
import boto3
import io
from datetime import datetime, timedelta, timezone
from collections import defaultdict

s3_client = boto3.client('s3')
sfn_client = boto3.client('stepfunctions')
sns_client = boto3.client('sns')

INVENTORY_BUCKET = "ciroh-devops-reporting"
INVENTORY_PREFIX = "ciroh-community-ngen-datastream/ciroh-community-ngen-datastream-inventory"
DATA_BUCKET = "ciroh-community-ngen-datastream"
STATE_MACHINE_ARN = "arn:aws:states:us-east-1:879381264451:stateMachine:nrds_orchestration_prod"
SNS_TOPIC_ARN = "arn:aws:sns:us-east-1:879381264451:NRDS-Weekly-Stats-Report"


def get_latest_inventory_manifest():
    """Get the latest inventory manifest."""
    response = s3_client.list_objects_v2(
        Bucket=INVENTORY_BUCKET,
        Prefix=f"{INVENTORY_PREFIX}/",
        Delimiter='/'
    )

    date_prefixes = [p['Prefix'] for p in response.get('CommonPrefixes', [])
                     if 'T' in p['Prefix'] and p['Prefix'].endswith('Z/')]

    if not date_prefixes:
        return None

    latest_prefix = sorted(date_prefixes)[-1]

    manifest_response = s3_client.get_object(
        Bucket=INVENTORY_BUCKET,
        Key=f"{latest_prefix}manifest.json"
    )

    manifest = json.loads(manifest_response['Body'].read().decode('utf-8'))
    manifest['inventory_date'] = latest_prefix.split('/')[-2]

    return manifest


def get_detailed_s3_stats(manifest):
    """Parse inventory parquet files efficiently - only read required columns."""
    try:
        import pyarrow.parquet as pq
        import pyarrow as pa
    except ImportError:
        return {"error": "pyarrow not available"}

    stats = {
        'total_size_bytes': 0,
        'total_objects': 0,
        'by_prefix': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
        'by_storage_class': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
        'by_date': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
        'largest_objects': [],
        'by_model': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
        'by_forecast_type': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
        'by_vpu': defaultdict(lambda: {'size_bytes': 0, 'object_count': 0}),
    }

    tracked_prefixes = [
        'outputs/cfe_nom/',
        'outputs/lstm/',
        'v2.2/ngen.DAILY/',
        'v2.2_resources/',
        'realizations/',
        'forcing/'
    ]

    # Track top 10 largest objects across all files
    import heapq
    largest_heap = []

    files_to_process = manifest.get('files', [])
    print(f"Processing {len(files_to_process)} inventory file(s) efficiently...")

    for idx, file_info in enumerate(files_to_process):
        file_key = file_info['key']
        print(f"  Reading file {idx + 1}/{len(files_to_process)}: {file_key.split('/')[-1]}")

        response = s3_client.get_object(Bucket=INVENTORY_BUCKET, Key=file_key)
        parquet_data = io.BytesIO(response['Body'].read())

        # Only read columns we need - much faster and less memory
        table = pq.read_table(parquet_data, columns=['key', 'size', 'storage_class'])

        # Use PyArrow compute for faster operations (avoid pandas)
        keys = table.column('key').to_pylist()
        sizes = table.column('size').to_pylist()
        storage_classes = table.column('storage_class').to_pylist()

        stats['total_objects'] += len(keys)
        stats['total_size_bytes'] += sum(s for s in sizes if s is not None)

        # Process each row
        for key, size, sc in zip(keys, sizes, storage_classes):
            if size is None:
                continue

            # Storage class
            if sc:
                stats['by_storage_class'][sc]['size_bytes'] += size
                stats['by_storage_class'][sc]['object_count'] += 1

            # By prefix
            for prefix in tracked_prefixes:
                if key.startswith(prefix):
                    stats['by_prefix'][prefix]['size_bytes'] += size
                    stats['by_prefix'][prefix]['object_count'] += 1
                    break

            # By model
            if '/cfe_nom/' in key:
                stats['by_model']['cfe_nom']['size_bytes'] += size
                stats['by_model']['cfe_nom']['object_count'] += 1
            elif '/lstm/' in key:
                stats['by_model']['lstm']['size_bytes'] += size
                stats['by_model']['lstm']['object_count'] += 1

            # By forecast type
            for ftype in ['short_range', 'medium_range', 'analysis_assim']:
                if f'/{ftype}/' in key:
                    stats['by_forecast_type'][ftype]['size_bytes'] += size
                    stats['by_forecast_type'][ftype]['object_count'] += 1
                    break

            # By VPU - extract VPU_XX from key
            if 'VPU_' in key:
                try:
                    vpu = key.split('VPU_')[1].split('/')[0].split('.')[0]
                    stats['by_vpu'][vpu]['size_bytes'] += size
                    stats['by_vpu'][vpu]['object_count'] += 1
                except:
                    pass

            # By date - extract ngen.YYYYMMDD
            if 'ngen.' in key:
                try:
                    date_part = key.split('ngen.')[1][:8]
                    if date_part.isdigit():
                        stats['by_date'][date_part]['size_bytes'] += size
                        stats['by_date'][date_part]['object_count'] += 1
                except:
                    pass

            # Track largest objects using heap (memory efficient)
            if len(largest_heap) < 10:
                heapq.heappush(largest_heap, (size, key))
            elif size > largest_heap[0][0]:
                heapq.heapreplace(largest_heap, (size, key))

        # Clear memory
        del table, keys, sizes, storage_classes

    # Get top 10 largest (sorted descending)
    stats['largest_objects'] = [
        {'key': key, 'size_gb': round(size / (1024**3), 2)}
        for size, key in sorted(largest_heap, reverse=True)
    ]

    # Convert sizes to readable format
    def convert_sizes(d):
        result = {}
        for k, v in d.items():
            result[k] = {
                'size_gb': round(v['size_bytes'] / (1024**3), 2),
                'size_tb': round(v['size_bytes'] / (1024**4), 4),
                'object_count': v['object_count']
            }
        return result

    stats['by_prefix'] = convert_sizes(stats['by_prefix'])
    stats['by_storage_class'] = convert_sizes(stats['by_storage_class'])
    stats['by_model'] = convert_sizes(stats['by_model'])
    stats['by_forecast_type'] = convert_sizes(stats['by_forecast_type'])
    stats['by_vpu'] = convert_sizes(stats['by_vpu'])

    # Sort by_date and keep last 7 days
    sorted_dates = sorted(stats['by_date'].keys(), reverse=True)[:7]
    stats['by_date'] = {d: convert_sizes({d: stats['by_date'][d]})[d] for d in sorted_dates}

    stats['total_size_gb'] = round(stats['total_size_bytes'] / (1024**3), 2)
    stats['total_size_tb'] = round(stats['total_size_bytes'] / (1024**4), 4)

    print(f"  Done! Total: {stats['total_size_tb']} TB, {stats['total_objects']:,} objects")

    return stats


def get_step_functions_stats_weekly():
    """Get Step Functions stats for the last 7 days."""
    now = datetime.now(timezone.utc)
    start_time = now - timedelta(days=7)

    stats = {
        'period': '7 days',
        'total': 0,
        'succeeded': 0,
        'failed': 0,
        'timed_out': 0,
        'aborted': 0,
        'by_day': defaultdict(lambda: {'succeeded': 0, 'failed': 0, 'total': 0}),
        'failures': []
    }

    for status in ['SUCCEEDED', 'FAILED', 'TIMED_OUT', 'ABORTED']:
        paginator = sfn_client.get_paginator('list_executions')

        try:
            for page in paginator.paginate(
                stateMachineArn=STATE_MACHINE_ARN,
                statusFilter=status,
                PaginationConfig={'MaxItems': 5000}
            ):
                for execution in page['executions']:
                    exec_start = execution['startDate'].replace(tzinfo=timezone.utc)
                    if exec_start >= start_time:
                        stats[status.lower()] += 1
                        stats['total'] += 1

                        day_key = exec_start.strftime('%Y-%m-%d')
                        stats['by_day'][day_key]['total'] += 1
                        if status == 'SUCCEEDED':
                            stats['by_day'][day_key]['succeeded'] += 1
                        else:
                            stats['by_day'][day_key]['failed'] += 1

                        # Collect failure details
                        if status == 'FAILED' and len(stats['failures']) < 20:
                            try:
                                exec_detail = sfn_client.describe_execution(
                                    executionArn=execution['executionArn']
                                )
                                input_data = json.loads(exec_detail.get('input', '{}'))
                                commands = input_data.get('commands', [''])[0]

                                vpu = 'unknown'
                                ftype = 'unknown'
                                if 'VPU_' in commands:
                                    vpu = commands.split('VPU_')[1].split('.')[0].split('/')[0].split("'")[0]
                                for ft in ['short_range', 'medium_range', 'analysis_assim']:
                                    if ft in commands:
                                        ftype = ft
                                        break

                                stats['failures'].append({
                                    'date': exec_start.strftime('%Y-%m-%d %H:%M'),
                                    'vpu': vpu,
                                    'forecast_type': ftype,
                                    'execution_id': execution['name'][:12]
                                })
                            except:
                                pass
        except Exception as e:
            print(f"Error getting {status} executions: {e}")

    # Calculate success rate
    completed = stats['succeeded'] + stats['failed']
    stats['success_rate_pct'] = round((stats['succeeded'] / completed * 100), 2) if completed > 0 else 0

    # Average per day
    stats['avg_per_day'] = round(stats['total'] / 7, 1)

    # Sort by_day
    stats['by_day'] = dict(sorted(stats['by_day'].items(), reverse=True))

    return stats


def format_email_report(s3_stats, sfn_stats, inventory_date):
    """Format a nice email report."""

    report = f"""
================================================================================
                    NRDS WEEKLY STATS REPORT
                    {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}
================================================================================

S3 BUCKET: ciroh-community-ngen-datastream
Inventory Date: {inventory_date}

--------------------------------------------------------------------------------
                           STORAGE SUMMARY
--------------------------------------------------------------------------------

Total Size:     {s3_stats['total_size_tb']} TB ({s3_stats['total_size_gb']:,} GB)
Total Objects:  {s3_stats['total_objects']:,}

BY MODEL:
  CFE_NOM:      {s3_stats['by_model'].get('cfe_nom', {}).get('size_tb', 0)} TB  ({s3_stats['by_model'].get('cfe_nom', {}).get('object_count', 0):,} objects)
  LSTM:         {s3_stats['by_model'].get('lstm', {}).get('size_tb', 0)} TB  ({s3_stats['by_model'].get('lstm', {}).get('object_count', 0):,} objects)

BY FORECAST TYPE:
  Short Range:        {s3_stats['by_forecast_type'].get('short_range', {}).get('size_tb', 0)} TB  ({s3_stats['by_forecast_type'].get('short_range', {}).get('object_count', 0):,} objects)
  Medium Range:       {s3_stats['by_forecast_type'].get('medium_range', {}).get('size_tb', 0)} TB  ({s3_stats['by_forecast_type'].get('medium_range', {}).get('object_count', 0):,} objects)
  Analysis Assim:     {s3_stats['by_forecast_type'].get('analysis_assim', {}).get('size_tb', 0)} TB  ({s3_stats['by_forecast_type'].get('analysis_assim', {}).get('object_count', 0):,} objects)

BY STORAGE CLASS:
"""
    for sc, data in s3_stats.get('by_storage_class', {}).items():
        report += f"  {sc:20} {data['size_tb']} TB  ({data['object_count']:,} objects)\n"

    report += f"""
--------------------------------------------------------------------------------
                         DATA BY VPU (Top 10)
--------------------------------------------------------------------------------
"""
    sorted_vpus = sorted(s3_stats.get('by_vpu', {}).items(),
                         key=lambda x: x[1]['size_gb'], reverse=True)[:10]
    for vpu, data in sorted_vpus:
        report += f"  VPU_{vpu:5}  {data['size_gb']:>10.2f} GB  ({data['object_count']:>8,} objects)\n"

    report += f"""
--------------------------------------------------------------------------------
                       DAILY OUTPUT (Last 7 Days)
--------------------------------------------------------------------------------
"""
    for date, data in list(s3_stats.get('by_date', {}).items())[:7]:
        report += f"  {date}:  {data['size_gb']:>10.2f} GB  ({data['object_count']:>6,} objects)\n"

    report += f"""
--------------------------------------------------------------------------------
                      LARGEST OBJECTS (Top 10)
--------------------------------------------------------------------------------
"""
    for obj in s3_stats.get('largest_objects', [])[:10]:
        key_short = obj['key'][-60:] if len(obj['key']) > 60 else obj['key']
        report += f"  {obj['size_gb']:>8.2f} GB  ...{key_short}\n"

    report += f"""
================================================================================
                        STEP FUNCTIONS (Last 7 Days)
================================================================================

Total Executions:    {sfn_stats['total']:,}
Succeeded:           {sfn_stats['succeeded']:,}
Failed:              {sfn_stats['failed']:,}
Success Rate:        {sfn_stats['success_rate_pct']}%
Average/Day:         {sfn_stats['avg_per_day']}

DAILY BREAKDOWN:
"""
    for day, data in list(sfn_stats.get('by_day', {}).items())[:7]:
        success_rate = round(data['succeeded'] / data['total'] * 100, 1) if data['total'] > 0 else 0
        report += f"  {day}:  {data['total']:>4} total  |  {data['succeeded']:>4} ok  |  {data['failed']:>3} failed  |  {success_rate}%\n"

    if sfn_stats.get('failures'):
        report += f"""
FAILURES THIS WEEK:
"""
        for f in sfn_stats['failures'][:10]:
            report += f"  {f['date']}  VPU_{f['vpu']:5}  {f['forecast_type']:20}  {f['execution_id']}\n"

    report += f"""
================================================================================
                              END OF REPORT
================================================================================

This report is auto-generated every Monday at 8:00 AM ET.
For questions, contact the NRDS team.
"""

    return report


def lambda_handler(event, context):
    """
    Generate and email weekly NRDS stats report.
    """
    print("Generating NRDS Weekly Stats Report...")

    # Get inventory manifest
    manifest = get_latest_inventory_manifest()
    inventory_date = manifest.get('inventory_date', 'unknown') if manifest else 'unknown'

    # Get S3 stats
    print("Parsing S3 inventory...")
    s3_stats = get_detailed_s3_stats(manifest)

    # Get Step Functions stats
    print("Getting Step Functions stats...")
    sfn_stats = get_step_functions_stats_weekly()

    # Format email
    print("Formatting report...")
    email_body = format_email_report(s3_stats, sfn_stats, inventory_date)

    # Send email via SNS
    print("Sending email...")
    try:
        response = sns_client.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f"NRDS Weekly Stats Report - {datetime.now(timezone.utc).strftime('%Y-%m-%d')}",
            Message=email_body
        )
        print(f"Email sent! MessageId: {response['MessageId']}")
    except Exception as e:
        print(f"Error sending email: {e}")
        raise e

    # Also print to logs
    print(email_body)

    return {
        'statusCode': 200,
        'body': json.dumps({
            'message': 'Weekly report sent',
            's3_total_tb': s3_stats.get('total_size_tb'),
            'sfn_success_rate': sfn_stats.get('success_rate_pct'),
            'sfn_total': sfn_stats.get('total')
        })
    }


if __name__ == "__main__":
    lambda_handler({}, None)
