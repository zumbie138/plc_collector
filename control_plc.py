from config import Config
from pymodbus.client.sync import ModbusTcpClient
import tkinter as tk
import re

class ControlPlc(Config):
    def __init__(self):
        self.client = ModbusTcpClient(self.PLC_IP, self.PLC_PORT)
        self.dados = {}
        
    def conectar(self):
        return self.client.connect()
    
    def acionar_parada_emergencia(self, m_key:str, m_value:int, acionado=True):
        '''Aciona a parada de emergencia pelo M0 ao M9 (1 aciona 0 desaciona)
        endereços:
        M0 = 0; M1 = 1; M2 = 2; M3 = 3; M4 = 4; M5 = 5; M6 = 6; M7 = 7; M8 = 8; M9 = 9 '''
        
        valor = 1 if acionado else 0
        result = self.client.write_coil(address=m_value, value=valor, slave=self.SLAVE_ID)
        print(f"{m_key} setado para {valor}, ({'ACIONADO' if valor == 1 else 'DESACIONADO'})")
        return not result.isError()
    
    def acionar_pulso_emergencia(self, acionado=True):
        '''Aciona a pulso de emergencia pelo M101 (1 aciona 0 desaciona)'''
        valor = 1 if acionado else 0
        result = self.client.write_coil(address=self.BASE_M_COIL + 101, value=valor, slave=self.SLAVE_ID)
        print(f"M101 setado para {valor}, ({'ACIONADO' if valor == 1 else 'DESACIONADO'})")
        return not result.isError()
    
    def ler_dados(self, button:str):
        '''le todos os dados salvos na memória do CLP'''
        memory_places = self.BUTTONS_MEMORY_LIST[button]
        values_list = list(memory_places.values())
        result_hr_c = self.client.read_holding_registers(address=self.BASE_C_HR + values_list[2], count=3, slave=self.SLAVE_ID)
        result_hr_t = self.client.read_holding_registers(address=self.BASE_T_HR + values_list[1], count=1, slave=self.SLAVE_ID)
        result_m_coil = self.client.read_coils(address=self.BASE_M_COIL + values_list[0], count=1, slave=self.SLAVE_ID)
        
        if not result_hr_c.isError() and not result_hr_t.isError() and not result_m_coil.isError():
            for key, value in memory_places.items():
                if re.fullmatch(r'C\d+', key):
                    self.dados[key] = result_hr_c.registers[value - values_list[2]]
                elif re.fullmatch(r'T\d+', key):
                    self.dados[key] = result_hr_t.registers[0]
                else:
                    self.dados[key] = result_m_coil.bits[0]
                
        return self.dados
    
    def fechar(self):
        self.client.close()
        

control = ControlPlc()
root = tk.Tk()
root.title('Controle do CLP')

def atualizar():
    try:
        for button in control.EMERGENCY_BUTTONS:
            dados = control.ler_dados(button)
            if dados:  # Verifica se dados não é None
                memory_places = control.BUTTONS_MEMORY_LIST.get(button, {})
                for key in memory_places.keys():
                    if key in dados_stringvar:
                        dados_stringvar[key].set(str(dados.get(key, 0)))
    except Exception as e:
        print(f"Erro na atualização: {e}")
    finally:
        root.after(500, atualizar)

dados_stringvar = {}

col=0
for i, button in enumerate(control.EMERGENCY_BUTTONS):
    dados = control.ler_dados(button)
    memory_places = control.BUTTONS_MEMORY_LIST[button]
    memory_list = list(memory_places.keys())
    first_key, first_value = next(iter(memory_places.items()))
    m_addr = control.BASE_M_COIL + first_value
    for key in memory_places.keys():
        dados_stringvar[key] = tk.StringVar(value='0')
        dados_stringvar[key].set(str(dados.get(key, 0)))
        
    c_parada = memory_list[2]
    t_segundo = memory_list[1]
    c_minuto = memory_list[3]
    c_hora = memory_list[4]
    if i > 4:
        linha = 0 + i % 5
        col = 5
    else:
        linha = i
    
    tk.Label(root, text=button, font=('Arial', 12)).grid(row=linha*5, column=col)
    tk.Label(root, text='Botão de parada:').grid(row=linha*5+1, column=col)
    tk.Button(
        root, 
        text='PARADA', 
        command=lambda k= first_key, v=m_addr :control.acionar_parada_emergencia(k, v, True)
        ).grid(row=linha*5+2, column=col)

    tk.Label(root, text='Botão de acionamento:').grid(row=linha*5+1, column=col+1)
    tk.Button(
        root, 
        text='ACIONAR', 
        command=lambda k= first_key, v=m_addr:control.acionar_parada_emergencia(k, v, False)
        ).grid(row=linha*5+2, column=col+1)

    tk.Label(root, text='Contador de paradas:').grid(row=linha*5+1, column=col+2)
    tk.Entry(root, textvariable=dados_stringvar[c_parada], state='readonly').grid(row=linha*5+1, column=col+3)


    tk.Label(root, text='Horas').grid(row=linha*5+3, column=col)
    tk.Label(root, text='minutos').grid(row=linha*5+3, column=col+1)
    tk.Label(root, text='segundos').grid(row=linha*5+3, column=col+2)

    tk.Entry(root, textvariable=dados_stringvar[c_hora], state='readonly').grid(row=linha*5+4, column=col)
    tk.Entry(root, textvariable=dados_stringvar[c_minuto], state='readonly').grid(row=linha*5+4, column=col+1)
    tk.Entry(root, textvariable=dados_stringvar[t_segundo], state='readonly').grid(row=linha*5+4, column=col+2)

atualizar()

root.mainloop()