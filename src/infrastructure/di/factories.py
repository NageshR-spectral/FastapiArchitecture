import urllib.parse
from sqlalchemy.engine.url import make_url
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from motor.motor_asyncio import AsyncIOMotorClient

# Generic Executors
from src.infrastructure.data_access.common.database_connector import SqlDapperExecutor, MongoExecutor
from src.infrastructure.data_access.common.database_connector import QueryManager
from src.application.common.utilities.logging_config import logger as app_logger


async def executor_factory(db_type: str, conn_string: str, query_manager: QueryManager):
    
    if db_type.lower() in ["postgres", "sqlserver"]:
        
        app_logger.info("db_type identified as SQL-based : %s", db_type)
        # Handle Password Encoding for special characters
        try:
            url_obj = make_url(conn_string)
            if url_obj.password:
                encoded_password = urllib.parse.quote_plus(url_obj.password)
                conn_string = conn_string.replace(url_obj.password, encoded_password)
        except Exception as e:
            print(f"Warning parsing connection string: {e}")
            app_logger.warning(f"Warning parsing connection string: {e}")

        # 1. UPDATE ENGINE SETTINGS HERE
        engine = create_async_engine(
            conn_string, 
            echo=False,
            
            # CRITICAL FIX 1: Check connection health before using
            pool_pre_ping=True,  
            
            # CRITICAL FIX 2: Recycle connections every 5 minutes (300 seconds)
            # This prevents connections from getting "too old"
            pool_recycle=300,    
            
            # Optional: Pool size limits
            pool_size=10,
            max_overflow=20
        )
        app_logger.info("SQLAlchemy engine created with enhanced pool settings.")
        # 2. Create Session Factory
        session = sessionmaker(
            engine, 
            class_=AsyncSession, 
            expire_on_commit=False
        )
        
        app_logger.info("Creating SQLAlchemy session...")
        yield SqlDapperExecutor(session, db_type, query_manager)
        
        app_logger.info("Disposing SQLAlchemy engine...")
        await engine.dispose()
        
    # ... mongo logic ...

    # 2. MONGODB
    elif db_type.lower() == "mongo":
        # Create fresh client
        client = AsyncIOMotorClient(conn_string)
        db = client.get_database("my_app_db") # Should ideally come from config too
        
        yield MongoExecutor(db, "notifications", query_manager)
        
        # Cleanup
        client.close()

    else:
        # Fallback or Error
        print(f"Unknown DB_TYPE: {db_type}")