from database import DatabaseSQL
from collector import CollectorPLC, ConnectPLC
from logger import ErrorLoggingCollector
from config import Config

import time
import sys
import subprocess

c = Config()
db = DatabaseSQL()
elc = ErrorLoggingCollector()

logger = elc.setup_logging()

connect = ConnectPLC(logger=logger)

logger.info('Iniciando PLC Collector')

subprocess.Popen(
    ['cmd', '/k', sys.executable, 'fake_plc_ladder_server.py'],
    creationflags=subprocess.CREATE_NEW_CONSOLE
)
time.sleep(10)
subprocess.Popen(
        [sys.executable, "control_plc.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
time.sleep(2)

client = connect.connect_modbus()
if not client:
    logger.error('Falha na conexão inicial. Tentando em background...')
    
connect.watchdog_thread.start()

logger.info(f'Collector rodando. Pooling a cada {c.POLL_SECONDS} s')
    
try:
    for button in c.EMERGENCY_BUTTONS:
        cp = CollectorPLC(client, button, logger)
        cp.start()
        time.sleep(0.1)
except KeyboardInterrupt:
    logger.info("Collector interrompido pelo usuário")
except Exception as e:
    logger.critical(f"Erro fatal: {e}", exc_info=True)

while True:
    time.sleep(1)