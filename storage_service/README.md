# Ceph Storage Module

Reusable Ceph (S3 compatible) storage layer using boto3.

## Features
- Create bucket
- Delete bucket
- List buckets
- Upload files
- List files
- Retrieve metadata
- Read file content
- Delete files

---

## CLI Usage

List buckets:
python main.py list-buckets

Create bucket:
python main.py create-bucket <name>

Upload file:
python main.py upload <bucket> <local_file> <object_name>

Get metadata:
python main.py metadata <bucket> <object>

Delete file:
python main.py delete-file <bucket> <object>
---

## Integration

Functions can be imported directly:

from ceph_storage.objects import upload_file