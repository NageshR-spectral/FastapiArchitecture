import boto3
from botocore.exceptions import NoCredentialsError
from logzero import logger
from flask import jsonify

def s3_file_mover(file_name ,source_key, destination_key):
    
    logger.info("File moving started")
    bucket_name = 'staibucket'
    # Initialize a session using DigitalOcean Spaces.
    s3 = boto3.client('s3',
        aws_access_key_id='',
        aws_secret_access_key='',
        endpoint_url=''
        )

    #Define the source and destination keys
    source_key = f'bordereau/mapping_files/{source_key}{file_name}'
    dest_key = f'bordereau/mapping_files/{destination_key}{file_name}'
    

        # Copy the file from the source folder to the destination folder
    copy_source = {
        'Bucket': bucket_name,
        'Key': source_key
    }
    try:

        s3.copy_object(
            CopySource=copy_source,
            Bucket=bucket_name,
            Key=dest_key
        )
        logger.info(f"File moved into {destination_key} Folder")
    except Exception as e:
        logger.error(f"Error while file moving in S3 bucket {str(e)}")
        return jsonify({'error': 'Missing file or filename parameter'}), 400    