import json
import boto3

sfn_client = boto3.client('stepfunctions')

def lambda_handler(event, context):
    """
    Automatically restart failed Step Functions executions.
    Triggered by CloudWatch Event rule on execution failure.
    """
    print(f"Received event: {json.dumps(event)}")

    # Extract execution details from CloudWatch Event
    detail = event.get('detail', {})
    execution_arn = detail.get('executionArn')
    state_machine_arn = detail.get('stateMachineArn')
    status = detail.get('status')

    if not execution_arn or status != 'FAILED':
        print(f"Skipping - not a failed execution. Status: {status}")
        return {'statusCode': 200, 'body': 'Skipped'}

    # Get the original execution input
    try:
        execution = sfn_client.describe_execution(executionArn=execution_arn)
        original_input = execution.get('input', '{}')

        # Parse input to check retry count
        input_data = json.loads(original_input)
        retry_count = input_data.get('auto_retry_count', 0)
        max_retries = 2

        if retry_count >= max_retries:
            print(f"Max retries ({max_retries}) reached for execution. Not retrying.")
            return {'statusCode': 200, 'body': 'Max retries reached'}

        # Increment retry count
        input_data['auto_retry_count'] = retry_count + 1

        # Start new execution
        response = sfn_client.start_execution(
            stateMachineArn=state_machine_arn,
            input=json.dumps(input_data)
        )

        new_execution_arn = response['executionArn']
        print(f"Started new execution: {new_execution_arn}")

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Execution restarted',
                'failed_execution': execution_arn,
                'new_execution': new_execution_arn,
                'retry_count': retry_count + 1
            })
        }

    except Exception as e:
        print(f"Error restarting execution: {str(e)}")
        raise e
