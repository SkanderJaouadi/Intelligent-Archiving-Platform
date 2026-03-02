# Ceph Storage Module

Reusable Ceph (S3 compatible) storage layer using boto3.

## Features
- Create bucket
- Delete bucket
- List buckets
- Upload files
- List files
- Retrieve metadata
- Get file content
- Delete files

---

## CLI Usage

List buckets:
poetry run python main.py list-buckets

Create bucket:
poerty run python main.py create-bucket <name_>

Upload file:
poetry run python main.py upload <bucket_name> <local_file> <object_name>

Get metadata:
poetry run python main.py metadata <bucket_name> <object_name>

Delete file:
poetry run python main.py delete-file <bucket_name> <object_name>

---

## Integration

Functions can be imported directly:

from ceph_storage.objects import upload_file