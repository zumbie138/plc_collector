import os
from dotenv import load_dotenv

class Config:
    load_dotenv()
    PLC_IP = str(os.getenv('PLC_IP'))
    PLC_PORT = int(os.getenv('PLC_PORT'))
    PLC_TIMEOUT = int(os.getenv('PLC_TIMEOUT'))
    SLAVE_ID = int(os.getenv('SLAVE_ID'))
    DB_PATH = str(os.getenv('DB_PATH'))
    POLL_SECONDS = float(os.getenv('POLL_SECONDS'))
    
    BASE_M_COIL = 0x0800   # M0.. (coils/bits)
    BASE_T_COIL = 0x0600   # T0.. (coils/bits)
    BASE_C_COIL = 0x0E00   # C0.. (coils/bits)
    
    BASE_T_HR = BASE_T_COIL #holdings dos temporizadores
    BASE_C_HR = BASE_C_COIL #holdings dos contadores
    
    MAX_ADDR = 0x10000 #máximo de endereços
    
    EMERGENCY_BUTTONS =[
        'Emergência do painel', 'Emergência do transpasse 1/2', 
        'Emergência do primeiro pé', 'Emergência do rolete de couro',
        'Emergência da dispança', 'Emergência SIF/cabeça/mesa1',
        'Emergência SIF/cabeça/mesa2', 'Emergência CordãoMesa/pilar',
        'Emergência serra carcaça', 'Emergência sequestro'
        ]

    BUTTONS_MEMORY_LIST = {
        'Emergência do painel':{
            'M0':   0,
            'T25':  25,
            'C112': 112,
            'C113': 113, 
            'C114': 114
        },
        
        'Emergência do transpasse 1/2':{
            'M1':  1,
            'T26': 26, 
            'C115':115, 
            'C116':116,  
            'C117':117
        },
        
        'Emergência do primeiro pé':{
            'M2':  2,
            'T27': 27, 
            'C118':118, 
            'C119':119, 
            'C120':120
        },
        
        'Emergência do rolete de couro':{
            'M3':  3,
            'T28': 28,
            'C121':121,
            'C122':122,
            'C123':123
        },
        
        'Emergência da dispança':{
            'M4':  4,
            'T29': 29,
            'C124':124,
            'C125':125, 
            'C126':126
        },
        
        'Emergência SIF/cabeça/mesa1':{
            'M5':  5,
            'T30': 30,
            'C127':127,
            'C128':128, 
            'C129':129
        },
        
        'Emergência SIF/cabeça/mesa2':{
            'M6':  6,
            'T31': 31,
            'C130':130,
            'C131':131, 
            'C132':132
        },
        
        'Emergência CordãoMesa/pilar':{
            'M7':  7,
            'T32': 32,
            'C133':133,
            'C134':134, 
            'C135':135
        },
        
        'Emergência serra carcaça':{
            'M8':  8,
            'T33': 33,
            'C136':136,
            'C137':137,
            'C138':138
        },
        
        'Emergência sequestro':{
            'M9':  9,
            'T34': 34,
            'C139':139,
            'C140':140,
            'C141':141
        }
        
    }