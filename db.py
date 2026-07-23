import os
import pyodbc
from dotenv import load_dotenv

load_dotenv()

def get_db_connection() -> pyodbc.Connection:
    try:
        server = os.getenv("DB_MS_HOSTNAME")
        username = os.getenv("DB_MS_USERNAME")
        password = os.getenv("DB_MS_PASSWORD")
        database = os.getenv("DB_MS_NAME")

        if not all([server, username, password, database]):
            # log_service.log_action(process_id, process_name, get_db_connection.__name__, 'Missing essential environment variables for database connection.', level=logging.WARNING)
            raise ValueError("Missing essential environment variables for database connection.")
        
        connection_string = f"""
            DRIVER={{ODBC Driver 11 for SQL Server}};
            SERVER={server};
            DATABASE={database};
            UID={username};
            PWD={password};
        """
        
        # log_service.log_action(process_id, process_name, get_db_connection.__name__, 'Attempting to connect to SQL Server database.', level=logging.INFO)
        
        cnxn = pyodbc.connect(connection_string)
        
        # log_service.log_action(process_id, process_name, get_db_connection.__name__, 'Successfully connected to SQL Server database.', level=logging.INFO)

        return cnxn

    except Exception as e:
        # log_service.log_exception(process_id, process_name, sys.exc_info())
        raise Exception(f"Error connecting to SQL Server: {str(e)}")
    
def close_db_connection(connection: pyodbc.Connection) -> None:
    try:
        connection.close()
    except Exception as e:
        raise Exception(f"Error closing database connection: {str(e)}")