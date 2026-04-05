import json
import boto3
import os
from datetime import datetime

def lambda_handler(event, context):
    """
    Triggered by CloudWatch alarm when EC2 CPU exceeds threshold.
    Logs the alarm details and could send SNS notification.
    """
    print(f"CPU Alert triggered at {datetime.now().isoformat()}")
    print(f"Event received: {json.dumps(event, indent=2)}")
    
    # Parse the SNS message from CloudWatch
    if 'Records' in event:
        for record in event['Records']:
            if record.get('EventSource') == 'aws:sns':
                message = json.loads(record['Sns']['Message'])
                alarm_name = message.get('AlarmName', 'Unknown')
                alarm_state = message.get('NewStateValue', 'Unknown')
                alarm_reason = message.get('NewStateReason', 'Unknown')
                
                print(f"\n{'='*50}")
                print(f"ALARM: {alarm_name}")
                print(f"STATE: {alarm_state}")
                print(f"REASON: {alarm_reason}")
                print(f"{'='*50}")
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'message': 'CPU alert processed successfully',
            'timestamp': datetime.now().isoformat()
        })
    }