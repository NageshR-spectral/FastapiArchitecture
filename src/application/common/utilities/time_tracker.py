import time
from logzero import logger
def timing_tracker(func):
    def wrapper(*args, **kwargs):
        start_time = time.time()
        result = func(*args, **kwargs)
        end_time = time.time()
        elapsed_time = end_time - start_time
        logger.info(f"Execution time for {func.__name__}: {elapsed_time} seconds")
        print(f"Execution time for {func.__name__}: {elapsed_time} seconds")
        return result
    return wrapper