import time
import pytz
import socket
import threading

import logging
import pandas as pd

from database import DatabaseSQL
from datetime import datetime
from config import Config
from typing import Optional, Dict, Any
from pymodbus.client.sync import ModbusTcpClient
from sqlalchemy import create_engine


class ConnectPLC(Config):
    def __init__(self, logger:logging):
        self.logger = logger
        self.client: Optional[ModbusTcpClient] = None
        self.tentativa_conexão = 0
        self.max_tentativas_conexão = 10
        self.ultima_conexão = 0
        self.force_reconnect = False
        self.metricas = {
            'leituras_sucesso': 0,
            'leituras_erro': 0,
            'reconexoes': 0,
            'ultima_leitura': None,
            'ultimo_erro': None
        }
        self.client_lock = threading.Lock()
        self.watchdog_thread = threading.Thread(target=self._watchdog, daemon=True)
        self.running = True

    def connect_modbus(self) -> Optional[ModbusTcpClient]:
        with self.client_lock:
            try:
                if self.client:
                    try: 
                        self.client.close()
                    except:
                        pass
                
                self.client = ModbusTcpClient(
                    self.PLC_IP,
                    port=self.PLC_PORT,
                    timeout=self.PLC_TIMEOUT,
                    retries=0,
                    retry_on_empty=True
                )
                
                if not self.client.connect():
                    self.logger.error(f' Falha na conexão com {self.PLC_IP}:{self.PLC_PORT}')
                    return None
                
                
                self.logger.info(f'Conectado ao CLP em {self.PLC_IP}:{self.PLC_PORT}')
                self.tentativa_conexão = 0
                self.ultima_conexão = time.time()
                self.metricas['reconexoes'] += 1
                
                if getattr(self.client, 'socket', None):
                    try:
                        self.client.socket.setsockopt(
                            socket.SOL_SOCKET, 
                            socket.SO_KEEPALIVE, 
                            1
                        )
                    except Exception as e:
                        self.logger.warning(f'SO_KEEPALIVE não foi setado: {e}')
                        
                return self.client
                
            except Exception as e:
                self.logger.error(f' Erro na conexão: {e}')
                self.metricas['ultimo_erro'] = str(e)
                return self.client
    
    def _reconnect(self) -> bool:
        if time.time() - self.ultima_conexão < 5:
            time.sleep(1)
        
        self.tentativa_conexão += 1
        backoff = min(30, 2 ** self.tentativa_conexão)
        
        self.logger.warning(f'Tentativa {self.tentativa_conexão} de reconexão em {backoff}s')
        
        if self.tentativa_conexão > self.max_tentativas_conexão:
            self.logger.critical('Máxima tentativa de conexão atingido!')
            return False
        
        time.sleep(backoff)
        return self.connect_modbus()
    
    def _watchdog(self):
        """Thread watchdog que monitora a saúde do sistema"""
        while self.running:
            try:
                time.sleep(60)  # Verifica a cada minuto
                
                # Verifica se houve leituras recentes
                if self.metricas['ultima_leitura']:
                    diff = (datetime.now() - self.metricas['ultima_leitura']).total_seconds()
                    if diff > 300:  # 5 minutos sem leitura
                        self.logger.warning(f"Watchdog: {diff}s sem leituras!")
                        
                        # Tenta reconectar
                        self.client = None
                        self._reconnect()
                
                # Log de status periódico
                self.logger.info(
                    f"Status - Leituras: OK={self.metricas['leituras_sucesso']}, "
                    f"ERRO={self.metricas['leituras_erro']}, "
                    f"RECONEXOES={self.metricas['reconexoes']}"
                )
                
            except Exception as e:
                self.logger.error(f"Erro no watchdog: {e}")

    def stop(self):
        """Para o collector graciosamente"""
        self.logger.info("Parando collector...")
        self.running = False
        
        if self.client:
            try:
                self.client.close()
                self.logger.info("Conexão Modbus fechada")
            except:
                pass
        
        self.logger.info("Collector parado")
        self.logger.info(f"Resumo final: {self.metricas}")
        
        
class CollectorPLC(Config):
    def __init__(self, client: ModbusTcpClient, button: str, logger: logging):
        self.logger = logger
        self.client = client
        self.button = button
        
        self.db_sql = DatabaseSQL()
        self.engine = create_engine(f'sqlite:///{self.DB_PATH}', echo=False)
        
        self.running = True
        self.collector_threading = threading.Thread(target=self.collect_data, daemon=True)

        
        self.mx_anterior = 0
        self.last_periodic_save = time.time()
        
        self.ultimo_desligamento: Optional[str] = None
        self.ultima_data_coleta: Optional[str] = None
        
        self.memory_places = self.BUTTONS_MEMORY_LIST[self.button]
        self.memory_list = list(self.memory_places.keys())
        
        self.logger.info("CollectorPLC inicializado")
        

                        
    def _current_time(self):
        return datetime.now(pytz.timezone('America/Campo_Grande')).strftime('%H:%M:%S')

    def _current_day(self):
        return datetime.now(pytz.timezone('America/Campo_Grande')).strftime('%d/%m/%Y')
    
    def start(self):
        self.logger.info('Colector rodando. Gravando em plc_data.db (tabela: readings)')
        self.logger.info(f'Collector do {self.button} iniciado.')
        
        self.running = True
        
        self.collector_threading.start()
    
    def stop(self):
        self.running = False
        if self.collector_threading.is_alive():
            self.collector_threading.join(timeout=5)
    
    def _read_values(self) -> Optional[dict]:
        # posições da memory list:
        # 0 -> memoria,
        # 1 -> temporizador segundos,
        # 2 -> contador paradas,
        # 3 -> contador minutos,
        # 4 -> contador horas
        
        mx_addr = self.memory_places[self.memory_list[0]]
        t_addr = self.memory_places[self.memory_list[1]]
        c_addr = self.memory_places[self.memory_list[2]]

        result_coil = self.client.read_coils(
            address=self.BASE_M_COIL + mx_addr,
            count=1,
            slave= self.SLAVE_ID
        )
        
        result_hr_t = self.client.read_holding_registers(
            address=self.BASE_T_HR + t_addr,
            count=1, 
            slave= self.SLAVE_ID
        )
        
        result_hr_c = self.client.read_holding_registers(
            address=self.BASE_C_HR + c_addr,
            count=3, 
            slave= self.SLAVE_ID
        )
        
        if result_coil.isError() or result_hr_t.isError() or result_hr_c.isError():
            self.logger.warning(f"Falha de leitura no botão {self.button}")
            return None
        
        return {
            'mx': int(result_coil.bits[0]),
            'contador_paradas': result_hr_c.registers[0],
            'temporizador_milisegundos':result_hr_t.registers[0],
            'contador_minutos': result_hr_c.registers[1],
            'contador_horas': result_hr_c.registers[2],
        }
    
    def _build_row(
        self,
        data_coleta: str,
        momento_desligamento: str,
        momento_acionamento: str,
        contador_paradas: int,
        temporizador_milisegundos: int,
        contador_minutos: int,
        contador_horas:int, 
    ) -> dict:
        tempo_total_segundos = (
            contador_horas * 3600 
            + contador_minutos * 60 
            + temporizador_milisegundos / 1000
        )
        return{
            'data_coleta': data_coleta,
            'momento_desligamento': momento_desligamento,
            'momento_acionamento': momento_acionamento,
            'contador_paradas': contador_paradas,
            'temporizador_milisegundos': temporizador_milisegundos,
            'contador_minutos': contador_minutos,
            'contador_horas': contador_horas,
            'tempo_total_segundos': tempo_total_segundos,
            'tipo': self.button,
        }
    
    def collect_data(self):
        try:
            while self.running:
                values =self._read_values()
                if values is None: 
                    time.sleep(self.POLL_SECONDS)
                    continue
                
                mx = values['mx']
                    
                if self.mx_anterior == 0  and mx == 1:
                    self.ultimo_desligamento = self._current_time()
                    self.ultima_data_coleta = self._current_day()
                    self.logger.info(f'{self.memory_list[0]} desligado : {self.ultimo_desligamento}')
                    self.logger.info(f'{self.button} desligado')

                if self.mx_anterior == 1 and mx == 0:
                    hora_acionamento = self._current_time()
                    self.logger.info(f'{self.memory_list[0]} acionado : {hora_acionamento}')
                    self.logger.info(f'{self.button} acionado')
                    
                    row = self._build_row(
                        data_coleta = self.ultima_data_coleta,
                        momento_desligamento= self.ultimo_desligamento,
                        momento_acionamento= hora_acionamento,
                        contador_paradas= values['contador_paradas'],
                        temporizador_milisegundos= values['temporizador_milisegundos'],
                        contador_minutos= values['contador_minutos'],
                        contador_horas= values['contador_horas']
                    )
                    self.db_sql.save_data(row, 'readings')
                
                
                now = time.time()
                if now - self.last_periodic_save >= 3600:
                    
                    row = self._build_row(
                        data_coleta = self._current_day,
                        momento_desligamento= '----',
                        momento_acionamento= '----',
                        contador_paradas = values['contador_paradas'],
                        temporizador_milisegundos= values['temporizador_milisegundos'],
                        contador_minutos= values['contador_minutos'],
                        contador_horas= values['contador_horas'],
                    )
                    self.db_sql.save_data(row, 'readings')
                    self.last_periodic_save = now
                    self.logger.info(f"Collector periódico de 1 hora salvo para {self.button}")
                
                self.mx_anterior = mx
                time.sleep(self.POLL_SECONDS)
        
        except Exception as e:
            self.logger.critical(f'Erro ao acessar os dados de {self.button}: {e}', exc_info=True)
        

    
        
        