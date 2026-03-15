import time
import threading
import traceback

from config import Config

from pymodbus.device import ModbusDeviceIdentification
from pymodbus.server.sync import StartTcpServer
from pymodbus.datastore import ModbusSlaveContext, ModbusServerContext, ModbusSequentialDataBlock


# =========================
# MAPA MODBUS DO CLP FALSO
# =========================
# Coils (bits):
#   0: M0   (parada de emergência / máquina desativada)
#   1: M101 (reset) -> tratado como pulso (0->1)

# Mapeamento para sua ladder:
# M0 (Botão emergência) -> Coil 0
# M101 (Reset) -> Coil 1
# C112 (Contador paradas) -> Holding Register 0
# T25 (Timer 1 minuto) -> Holding Register 1 
# C113 (Contador minutos) -> Holding Register 2
# C114 (Contador horas) -> Holding Register 3
# C116 -> Holding Register 4

class FakePlcServer(Config):
    def __init__(self):
        store = ModbusSlaveContext(
            co=ModbusSequentialDataBlock(0, [0] * self.MAX_ADDR),  #coils
            hr=ModbusSequentialDataBlock(0, [0] * self.MAX_ADDR),  #holding requests
            di=ModbusSequentialDataBlock(0, [0] * self.MAX_ADDR),  #discrete inputs
            ir=ModbusSequentialDataBlock(0, [0] * self.MAX_ADDR),  #input registers
        )
        self.context = ModbusServerContext(slaves=store, single=True)

        # Configura identificação do dispositivo
        self.identity = ModbusDeviceIdentification()
        self.identity.VendorName = 'Delta Electronics, Inc.'
        self.identity.ProductCode = 'DVP'
        self.identity.VendorUrl = 'http://www.deltaww.com'
        self.identity.ProductName = 'Delta DVP Series PLC'
        self.identity.ModelName = 'DVP28SV + DVPEN01'
        self.identity.MajorMinorRevision = '1.0'

    def start(self):
        print(f'Iniciando simulação de CLP Delta (ladder) em {self.PLC_IP}:{self.PLC_PORT}')
        server_thread = threading.Thread(
        target=self._run_server,
        daemon=True
        )
        server_thread.start()    

    def _run_server(self):
        StartTcpServer(
            context=self.context,
            identity=self.identity,
            address=(self.PLC_IP, self.PLC_PORT)
        )
        
    def get_context(self):
        return self.context

class LadderExecute(Config):
    def __init__(self, button, context):
        self.button = button
        self.context = context
        # Variáveis fixas da ladder
        self.M101 = 0  # Reset geral
        self.temporizador_running = 0
        
        # posições:
        # 0 -> memoria,
        # 1 -> contador paradas,
        # 2 -> contador segundos,
        # 3 -> contador minutos,
        # 4 -> contador horas
        self.memorys_places = self.BUTTONS_MEMORY_LIST[button]
        self.memorys_list = list(self.memorys_places.keys()) 
        self.plc_memory = {
            self.memorys_list[0]: 0,
            self.memorys_list[1]: 0,
            self.memorys_list[2]: 0,
            self.memorys_list[3]: 0,
            self.memorys_list[4]: 0
            }
        
        # Variáveis de simulação
        self.tempo_total_desativado_ms = 0  # Tempo total em milissegundos
        self.ultimo_tempo_ativo = time.time() * 1000  # Em ms
        self.maquina_desativada = False
        self.ladder_thread = threading.Thread(target=self.execute_ladder, daemon=True)
        self.running = False
        
        
    def get_coil(self, addr: int) -> int:
        return int(self.context[0].getValues(1, addr, count=1)[0])

    def set_coil(self, addr:int, val:int):
        self.context[0].setValues(1, addr, [int(val)])
        
    def get_hr(self, addr:int) -> int:
        return int(self.context[0].getValues(3, addr, count=1)[0])

    def set_hr(self, addr:int, val:int):
        self.context[0].setValues(3, addr, [int(val) & 0xFFFF])
        
    def get_ir(self, addr:int) -> int:
        return int(self.context[0].getValues(4, addr, count=1)[0])

    def set_ir(self, addr:int, val):
        self.context[0].setValues(4, addr, [val])
    
    def execute_ladder(self):
        '''Logica de loop da programação ladder'''
        
        print(f'[{self.button}] Ladder iniciada')
        ciclo_ms = 10 # Ciclo de execução da ladder (10ms, típico de CLP)
        
        memoria_addr = self.BASE_M_COIL + self.memorys_places[self.memorys_list[0]]
        temporizador_addr = self.BASE_T_HR + self.memorys_places[self.memorys_list[1]]
        contador_paradas_addr = self.BASE_C_HR + self.memorys_places[self.memorys_list[2]]
        contador_minutos_addr = self.BASE_C_HR + self.memorys_places[self.memorys_list[3]]
        contador_horas_addr = self.BASE_C_HR + self.memorys_places[self.memorys_list[4]]
        
        while self.running:
            ciclo_inicio = time.time() * 1000
            
            try:
                #Lê estados dos coils (controles externos)
                # Lê Coil 0, 1, 2, 3, 4, 6, 7, 8, 9 (M0, M1, M2, M3, M4, M5, M6, M7, M8, M9)
                self.plc_memory[self.memorys_list[0]] = self.get_coil(memoria_addr)
                self.M101 = self.get_coil(self.BASE_M_COIL + 101) # Lê Coil 10 (M101)
                
                #Lógica do CONTADOR DE PARADA DE EMERGÊNCIA (C112)
                if self.plc_memory[self.memorys_list[0]] == 1 and not self.maquina_desativada:
                    #se M0 acionado pela primeira vez
                    self.maquina_desativada = True
                    #contador de paradas
                    self.plc_memory[self.memorys_list[2]] += 1
                    print(f'{self.memorys_list[2]} Parada de emergência #{self.plc_memory[self.memorys_list[2]]}')
                
                #reset de contadores:
                if self.M101 == 1:
                    #reseta todos os contadores de parada
                    self.plc_memory[self.memorys_list[1]] = 0
                    print(f'Contador {self.memorys_list[2]} resetado.')
                    self.temporizador_running = 0
                    #reseta todos os contador de segundos
                    self.plc_memory[self.memorys_list[2]] = 0
                    print(f'Temporizador {self.memorys_list[1]} resetado.')
                    #reseta todos os contador de minutos
                    self.plc_memory[self.memorys_list[3]] = 0
                    print(f'Contador {self.memorys_list[3]} resetado.')
                    #reseta todos os contadores de horas
                    self.plc_memory[self.memorys_list[4]] = 0
                    print(f'Contador {self.memorys_list[4]} resetado.')
                    
                #Lógica do TEMPORIZADOR T25 (60000ms = 1 minuto)
                if self.plc_memory[self.memorys_list[0]] == 1 and self.temporizador_running == 0:
                    self.plc_memory[self.memorys_list[1]] = 0
                    self.temporizador_running = 1
                    print(f'{self.memorys_list[1]} Timer iniciado (1 minuto)')
                
                if self.plc_memory[self.memorys_list[0]] == 1 and self.temporizador_running == 1:
                    self.plc_memory[self.memorys_list[1]] += ciclo_ms #soma os ciclos de segundo no temporizador de mili segundos
                    
                    if self.plc_memory[self.memorys_list[1]] >= 60000:  #60000 ms = 1 minuto
                        self.plc_memory[self.memorys_list[3]] += 1 #adiciona 1 no contador de minutos
                        self.plc_memory[self.memorys_list[1]] = 0 #zera o temporizador de segundos
                        self.temporizador_running = 0
                        print(f'{self.memorys_list[3]} Minuto completado. Total: {self.plc_memory[self.memorys_list[3]]} minutos')
                        
                        #acionar contador de horas
                        if self.plc_memory[self.memorys_list[3]] >= 60:
                            self.plc_memory[self.memorys_list[4]] += 1 #adiciona mais uma hora no contador
                            self.plc_memory[self.memorys_list[3]] = 0 #zera contador de minutos
                            print(f'{self.memorys_list[4]} Hora completada. Total: {self.plc_memory[self.memorys_list[4]]} horas')
                            if self.plc_memory[self.memorys_list[4]] >= 24:
                                self.plc_memory[self.memorys_list[4]] = 0 #zera contador de horas se passou de 24h
                            
                #calcula tempo total desativado
                if self.plc_memory[self.memorys_list[0]] == 1:
                    tempo_atual = time.time() * 1000
                    self.tempo_total_desativado_ms += (tempo_atual - self.ultimo_tempo_ativo)
                self.ultimo_tempo_ativo = time.time() * 1000
                
                #setando holders    
                self.set_hr(contador_paradas_addr, self.plc_memory[self.memorys_list[2]])    #Holding Register reservado para contador de paradas
                self.set_hr(temporizador_addr, self.plc_memory[self.memorys_list[1]])    #Holding Register reservado para temporizador segundos
                self.set_hr(contador_minutos_addr, self.plc_memory[self.memorys_list[3]])    #Holding Register reservado para contador de minutos
                self.set_hr(contador_horas_addr, self.plc_memory[self.memorys_list[4]])    #Holding Register reservado para contador de horas
                
                # Input Registers (dados calculados)
                tempo_total_segundos = int(self.tempo_total_desativado_ms / 1000)
                horas = tempo_total_segundos // 3600
                minutos = (tempo_total_segundos % 3600) // 60
                segundos = tempo_total_segundos % 60
                
                #setando input registers
                self.set_ir(temporizador_addr, self.plc_memory[self.memorys_list[1]]) #Input Register temportizador segundos
                self.set_ir(contador_minutos_addr,self.plc_memory[self.memorys_list[3]]) #Input Register temporizador minutos
                self.set_ir(contador_horas_addr,self.plc_memory[self.memorys_list[4]]) #Input Register temporizador horas
                self.set_ir(self.memorys_places[self.memorys_list[0]], self.plc_memory[self.memorys_list[0]]) #Input Register memoria ativada ou não
                self.set_ir(100, self.M101) #Input Register 5
                
                
                if self.plc_memory[self.memorys_list[0]] == 0 and self.maquina_desativada:
                    self.maquina_desativada = False
                    print('[Sistema] Máquina reativada')
                 # Controle do ciclo (mantém aproximadamente 10ms)
            except Exception as e:
                print(f'Erro na execução da ladder: {str(e)}')
                print(traceback.format_exc())
                
            ciclo_fim = time.time() * 1000
            tempo_ciclo = ciclo_fim - ciclo_inicio
        
            if tempo_ciclo < ciclo_ms:
                time.sleep((ciclo_ms - tempo_ciclo) / 1000)
    def start(self):
        self.running = True
        self.ladder_thread.start()
                
    def stop(self):
        self.running = False
if __name__ == "__main__":
    c = Config()
    simulador = FakePlcServer()
    context = simulador.get_context()
    for button in c.EMERGENCY_BUTTONS:
        ladder = LadderExecute(button, context)
        ladder.start()
        time.sleep(0.5)
    
    simulador.start()
    
    while True:
        time.sleep(1)