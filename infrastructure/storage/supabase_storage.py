
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

def get_supabase_client() -> Client:
    url = os.getenv("S3_URL")
    secret_key = os.getenv("S3_SECRET_KEY")

    if not url or not secret_key:
        raise ValueError("Supabase storage credentials are missing")

    return create_client(url, secret_key)

def upload_file(uploaded_file, storage_path: str):
    client = get_supabase_client()
    bucket = os.getenv("S3_BUCKET_NAME")

    uploaded_file.seek(0)
    file_bytes = uploaded_file.read()

    response = client.storage.from_(bucket).upload(
        path=storage_path,
        file=file_bytes,
        file_options={"upsert": "true"}
    )

    return response

def download_file(storage_path: str, destination_path: str):
    client = get_supabase_client()
    bucket = os.getenv("S3_BUCKET_NAME")

    response = client.storage.from_(bucket).download(storage_path)

    with open(destination_path, "wb") as file:
        file.write(response)

    return destination_path


def delete_file(storage_path: str):
    client = get_supabase_client()
    bucket = os.getenv("S3_BUCKET_NAME")

    return client.storage.from_(bucket).remove([storage_path])
