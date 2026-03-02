import boto3
from botocore.client import Config


ACCESS_KEY = os.getenv("CEPH_ACCESS_KEY")
SECRET_KEY = os.getenv("CEPH_SECRET_KEY")
ENDPOINT = os.getenv("CEPH_ENDPOINT")

def get_client():
    return boto3.client(
        's3',
        endpoint_url=ENDPOINT,
        aws_access_key_id=ACCESS_KEY,
        aws_secret_access_key=SECRET_KEY,
        config=Config(signature_version='s3v4'),
        region_name='us-east-1'
    )