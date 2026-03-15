from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from config import Config
import pandas as pd


class DatabaseSQL(Config):
    def __init__(self):
        self.engine = create_engine(f'sqlite:///{self.DB_PATH}', echo=False)
        self.create_table()
    
    def get_engine(self):
        return self.engine
        
    def create_table(self):
        try:
            with self.engine.connect() as conn:
                conn.execute(text('''
                    CREATE TABLE IF NOT EXISTS readings(
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                        data_coleta TEXT,
                        momento_desligamento TEXT,
                        momento_acionamento TEXT,
                        contador_paradas INTEGER,
                        temporizador_milisegundos INTEGER,
                        contador_minutos INTEGER,
                        contador_horas INTEGER,
                        tempo_total_segundos INTEGER,
                        tipo TEXT,
                        created at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                '''))
        except SQLAlchemyError as e:
            raise e
    
    def save_data(self, row:dict, table:str):
        pd.DataFrame([row]).to_sql(f'{table}', self.engine, if_exists='append', index=False)
    
    def log_erro_banco(self, error_type: str, error_message: str):
        """Registra erro no banco de dados"""
        try:
            with self.engine.connect() as conn:
                conn.execute(
                    text("""
                        INSERT INTO error_log (error_type, error_message)
                        VALUES (:type, :message)
                    """),
                    {"type": error_type, "message": error_message}
                )
                conn.commit()
        except:
            pass
    
    
    
    def read_table(self, table:str) -> pd.DataFrame:
        with self.engine.connect() as conn:
            q = text(f'''
                SELECT * FROM {table}
            ''')
            df = pd.read_sql(q, conn)

        return df