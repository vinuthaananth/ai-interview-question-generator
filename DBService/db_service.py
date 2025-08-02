import os
import boto3
import psycopg2
from psycopg2 import pool
from psycopg2.extras import execute_batch
import json
from dotenv import load_dotenv
from datetime import datetime

# Load environment variables
load_dotenv()

def log(message):
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)

class DBService:
    def __init__(self):
        try:
            secrets_client = boto3.client('secretsmanager', region_name=os.getenv('IAI_AWS_REGION', 'us-east-1'))
            secret_name = os.getenv('IAI_DB_SECRET_NAME', 'db_credentials')

            log(f"Fetching secrets for {secret_name}...")
            secret_value = secrets_client.get_secret_value(SecretId=secret_name)
            secrets = json.loads(secret_value['SecretString'])
            log("Secrets fetched successfully.")

            self.db_host = os.getenv('IAI_DB_HOST', 'localhost')
            self.db_port = int(os.getenv('IAI_DB_PORT', 5432))
            self.db_name = os.getenv('IAI_DB_NAME', 'lambda_db')
            self.db_user = secrets['username']
            self.db_password = secrets['password']

            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                minconn=1,
                maxconn=10,
                host=self.db_host,
                port=self.db_port,
                dbname=self.db_name,
                user=self.db_user,
                password=self.db_password
            )

            log(f"DBService initialized with host: {self.db_host}, db: {self.db_name}")
        except psycopg2.DatabaseError as db_error:
            log(f"Database error during DBService init: {db_error}")
            raise
        except Exception as e:
            log(f"Unexpected error initializing DBService: {e}")
            raise

    def execute_batch_query(self, query, query_params_list):
        conn = None
        cursor = None
        try:
            log(f"Inserting batch of {len(query_params_list)} questions")
            conn = self.connection_pool.getconn()
            cursor = conn.cursor()
            execute_batch(cursor, query, query_params_list)
            conn.commit()
            log("Batch insert committed.")
        except psycopg2.DatabaseError as db_error:
            log(f"Database error during batch insert: {db_error}")
            raise
        except Exception as e:
            log(f"Unexpected error during batch insert: {e}")
            raise
        finally:
            if cursor:
                cursor.close()
            if conn:
                self.connection_pool.putconn(conn)

    def get_max_question_id(self) -> int:
        conn = None
        cursor = None
        try:
            conn = self.connection_pool.getconn()
            cursor = conn.cursor()
            cursor.execute("SELECT COALESCE(MAX(id), 0) FROM question")
            max_id = cursor.fetchone()[0]
            return max_id
        except Exception as e:
            log(f"Error fetching max question ID: {e}")
            raise
        finally:
            if cursor:
                cursor.close()
            if conn:
                self.connection_pool.putconn(conn)
