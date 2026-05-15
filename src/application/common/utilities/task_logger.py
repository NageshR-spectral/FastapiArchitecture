import logging
import os
import uuid
from contextlib import contextmanager

@contextmanager
def task_logger_context(identifier: str):
    """
    Creates a unique logger and file handler for a specific task/request.
    Ensures logs are isolated to a specific file.
    """
    # 1. Generate Unique Path
    # Ensure logs directory exists
    os.makedirs("logs", exist_ok=True)
    
    unique_id = uuid.uuid4().hex[:8]
    log_filename = f"logs/{identifier}_{unique_id}.log"
    
    # 2. Create Isolated Logger (Not Global)
    logger_name = f"task_{identifier}_{unique_id}"
    task_logger = logging.getLogger(logger_name)
    task_logger.setLevel(logging.INFO)
    
    # Avoid propagation to root logger (which prints to console/global log)
    # Set to True if you ALSO want it in the main application.log
    task_logger.propagate = False 

    # 3. Attach File Handler
    file_handler = logging.FileHandler(log_filename, mode='w', encoding='utf-8')
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    file_handler.setFormatter(formatter)
    task_logger.addHandler(file_handler)

    try:
        yield task_logger, log_filename
    finally:
        # 4. Cleanup (Crucial for Memory/File Locks)
        task_logger.removeHandler(file_handler)
        file_handler.close()