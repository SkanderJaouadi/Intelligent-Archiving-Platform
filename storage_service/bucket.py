from config.config import get_client

client = get_client()


def create_bucket(bucket_name: str):
    client.create_bucket(Bucket=bucket_name)
    return f"Bucket '{bucket_name}' created."


def list_buckets():
    response = client.list_buckets()
    return [b["Name"] for b in response["Buckets"]]


def delete_bucket(bucket_name: str):
    client.delete_bucket(Bucket=bucket_name)
    return f"Bucket '{bucket_name}' deleted."