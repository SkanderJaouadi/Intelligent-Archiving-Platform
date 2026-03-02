from config.config import get_client
from io import BytesIO

client = get_client()


def upload_file(bucket, file_path, object_name):
    with open(file_path, "rb") as f:
        client.put_object(
            Bucket=bucket,
            Key=object_name,
            Body=f
        )

    return f"{object_name} uploaded to {bucket}"


def list_files(bucket):
    response = client.list_objects_v2(Bucket=bucket)

    if "Contents" not in response:
        return []

    return [obj["Key"] for obj in response["Contents"]]


def delete_file(bucket, object_name):
    client.delete_object(
        Bucket=bucket,
        Key=object_name
    )
    return f"{object_name} deleted."


def get_file_metadata(bucket, object_name):
    response = client.head_object(
        Bucket=bucket,
        Key=object_name
    )

    return {
        "size": response.get("ContentLength"),
        "content_type": response.get("ContentType"),
        "last_modified": str(response.get("LastModified")),
        "etag": response.get("ETag"),
        "accept_ranges": response.get("AcceptRanges"),
        "user_metadata": response["Metadata"],
    }


def get_file_stream(bucket: str, object_name: str):
    """
    Retrieve file as memory stream
    Used for PDF/Image OCR processing
    """

    response = client.get_object(
        Bucket=bucket,
        Key=object_name
    )

    file_bytes = response["Body"].read()

    return BytesIO(file_bytes)