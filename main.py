from machine import mem32, Pin, ADC, TouchPad, PWM
import time

# Registros GPIO
GPIO_OUT_REG = 0x3FF44004
GPIO_OUT_W1TS_REG = 0x3FF44008
GPIO_OUT_W1TC_REG = 0x3FF4400C
GPIO_OUT1_W1TS_REG = 0x3FF44014
GPIO_OUT1_W1TC_REG = 0x3FF44018
GPIO_ENABLE_W1TS_REG = 0x3FF44024
GPIO_ENABLE1_W1TS_REG = 0x3FF44030
GPIO_IN_REG = 0x3FF4403C
GPIO_PIN_BASE = 0x3FF4406C
FUN_IE_BIT, FUN_WPU_BIT = 12, 10

# Pines
S1_R, S1_Y, S1_G = 22, 21, 18
S2_R, S2_Y, S2_G = 19, 23, 5
S3_R, S3_Y, S3_G = 13, 12, 14
S4_R, S4_Y, S4_G = 27, 16, 17
P1_R, P1_G = 25, 26
P2_R, P2_G = 2, 4
BUZZER_PIN, HEART_BUTTON_PIN, TOUCH_PIN = 15, 32, 33
ALL_PINS = [S1_R, S1_Y, S1_G, S2_R, S2_Y, S2_G, S3_R, S3_Y, S3_G, S4_R, S4_Y, S4_G, P1_R, P1_G, P2_R, P2_G, BUZZER_PIN]
BUTTON_PIN, POT_PIN = 0, 34
TOUCH_THRESHOLD = 300

# Inicializar pines
mask = sum(1 << p for p in ALL_PINS if p < 32)
mem32[GPIO_ENABLE_W1TS_REG] = mask
mem32[GPIO_OUT_W1TC_REG] = mask
mask_high = sum(1 << (p - 32) for p in ALL_PINS if p >= 32)
mem32[GPIO_ENABLE1_W1TS_REG] = mask_high
mem32[GPIO_OUT1_W1TC_REG] = mask_high
mem32[GPIO_PIN_BASE + 4 * BUTTON_PIN] |= (1 << FUN_IE_BIT) | (1 << FUN_WPU_BIT)
mem32[GPIO_PIN_BASE + 4 * HEART_BUTTON_PIN] |= (1 << FUN_IE_BIT) | (1 << FUN_WPU_BIT)

# Configurar PWM para el buzzer
buzzer = PWM(Pin(BUZZER_PIN), freq=1000, duty=0)  # Frecuencia de 1000 Hz, duty 0 (apagado)

# ADC y Touch
try:
    pot = ADC(Pin(POT_PIN))
    pot.atten(ADC.ATTN_11DB)
    pot.width(ADC.WIDTH_12BIT)
    touch = TouchPad(Pin(TOUCH_PIN))
except Exception as e:
    print(f"Error ADC GPIO{POT_PIN} o Touch GPIO{TOUCH_PIN}: {e}")
    raise

# Configurar pulsadores con pull-up
try:
    button = Pin(BUTTON_PIN, Pin.IN, Pin.PULL_UP)
    heart_button = Pin(HEART_BUTTON_PIN, Pin.IN, Pin.PULL_UP)
except Exception as e:
    print(f"Error configuración pulsadores GPIO{BUTTON_PIN} o GPIO{HEART_BUTTON_PIN}: {e}")
    raise

# Control de LEDs y Buzzer
def led_on(pin):
    mem32[GPIO_OUT_W1TS_REG if pin < 32 else GPIO_OUT1_W1TS_REG] = 1 << (pin if pin < 32 else pin - 32)

def led_off(pin):
    mem32[GPIO_OUT_W1TC_REG if pin < 32 else GPIO_OUT1_W1TC_REG] = 1 << (pin if pin < 32 else pin - 32)

def led_value(pin):
    return (mem32[GPIO_OUT_REG if pin < 32 else GPIO_OUT1_REG] & (1 << (pin if pin < 32 else pin - 32))) != 0

def led_toggle(pin):
    led_off(pin) if led_value(pin) else led_on(pin)

def all_off():
    mem32[GPIO_OUT_W1TC_REG] = mask
    mem32[GPIO_OUT1_W1TC_REG] = mask_high

def set_semaforo(r, y, g, estado):
    [led_on(r), led_off(y), led_off(g)] if estado == "R" else \
    [led_off(r), led_on(y), led_off(g)] if estado == "Y" else \
    [led_off(r), led_off(y), led_on(g)] if estado == "G" else \
    [led_off(r), led_off(y), led_off(g)]

def set_peatonal(r, g, estado):
    [led_on(r), led_off(g)] if estado == "R" else \
    [led_off(r), led_on(g)] if estado == "G" else \
    [led_off(r), led_off(g)]

# Estado
def get_semaforo(r, y, g):
    return "R" if led_value(r) else "Y" if led_value(y) else "G" if led_value(g) else "OFF"

def get_peatonal(r, g):
    return "R" if led_value(r) else "G" if led_value(g) else "OFF"

# Tiempos
def get_times():
    try:
        val = sum(pot.read() for _ in range(5)) // 5
        print(f"ADC: {val}")
        return 4 + int((val/4095)*6), 2 + int((val/4095)*3)
    except Exception:
        print("Error ADC. Valores por defecto.")
        return 7, 3

# Interrupciones
button_pressed = False
heart_mode = False
last_button_press = 0
DEBOUNCE_MS = 200

def button_handler(pin):
    global button_pressed, last_button_press
    if time.ticks_ms() - last_button_press > DEBOUNCE_MS:
        button_pressed = True
        last_button_press = time.ticks_ms()
        print(f"Pulsador GPIO{BUTTON_PIN}: Cruce peatonal")

def heart_handler(pin):
    global heart_mode, last_button_press
    if time.ticks_ms() - last_button_press > DEBOUNCE_MS:
        heart_mode = not heart_mode
        last_button_press = time.ticks_ms()
        print(f"Pulsador GPIO{HEART_BUTTON_PIN}: Modo cardiaco {'activado' if heart_mode else 'desactivado'}")
        print(f"Estado GPIO{HEART_BUTTON_PIN}: {pin.value()}")

try:
    button.irq(trigger=Pin.IRQ_FALLING, handler=button_handler)
    heart_button.irq(trigger=Pin.IRQ_FALLING, handler=heart_handler)
except Exception as e:
    print(f"Error configurando interrupciones GPIO{BUTTON_PIN} o GPIO{HEART_BUTTON_PIN}: {e}")
    raise

# Cruce peatonal
def activar_cruce_peatonal():
    global button_pressed
    print("🚶 Cruce peatonal")
    prev_s2, prev_s3 = get_semaforo(S2_R, S2_Y, S2_G), get_semaforo(S3_R, S3_Y, S3_G)
    prev_p1, prev_p2 = get_peatonal(P1_R, P1_G), get_peatonal(P2_R, P2_G)
    set_semaforo(S2_R, S2_Y, S2_G, "Y"); set_semaforo(S3_R, S3_Y, S3_G, "Y")
    time.sleep(2)
    set_semaforo(S2_R, S2_Y, S2_G, "R"); set_semaforo(S3_R, S3_Y, S3_G, "R")
    set_peatonal(P1_R, P1_G, "G"); set_peatonal(P2_R, P2_G, "G")
    time.sleep(5)
    set_semaforo(S2_R, S2_Y, S2_G, prev_s2); set_semaforo(S3_R, S3_Y, S3_G, prev_s3)
    set_peatonal(P1_R, P1_G, prev_p1); set_peatonal(P2_R, P2_G, prev_p2)
    button_pressed = False

# Simulación de ritmo cardíaco
def simulate_heart_rate():
    try:
        val = touch.read()
        print(f"Touch GPIO{TOUCH_PIN}: {val}")
        if val < TOUCH_THRESHOLD:
            val = max(100, min(val, 800))
            pulse_delay_ms = (val - 100) * (1000 - 600) // (800 - 100) + 600
            led_on(P1_G)
            buzzer.duty(512)  # Activar buzzer con 50% de duty cycle
            time.sleep_ms(100)
            led_off(P1_G)
            buzzer.duty(0)  # Apagar buzzer
            time.sleep_ms(pulse_delay_ms - 100)
            print(f"Pulso: ~{60000 // pulse_delay_ms} BPM")
        else:
            led_off(P1_G)
            buzzer.duty(0)  # Asegurar que el buzzer esté apagado
            print("Esperando toque...")
        return True
    except Exception:
        print("Error TouchPad. Desactivando modo cardiaco.")
        buzzer.duty(0)  # Apagar buzzer en caso de error
        return False

# Escenario
def escenario(S1, S2, S3, S4, P1, P2, green, change):
    global button_pressed
    set_semaforo(*S1); set_semaforo(*S2); set_semaforo(*S3); set_semaforo(*S4)
    set_peatonal(*P1); set_peatonal(*P2)
    t0 = time.time()
    while time.time() - t0 < green:
        if button_pressed: activar_cruce_peatonal()
        time.sleep(0.1)
    set_semaforo(S1[0], S1[1], S1[2], "Y"); set_semaforo(S2[0], S2[1], S2[2], "Y")
    set_semaforo(S3[0], S3[1], S3[2], "Y"); set_semaforo(S4[0], S4[1], S4[2], "Y")
    for _ in range(int(change / 0.5)):
        if button_pressed: activar_cruce_peatonal()
        for peat in [P1, P2]:
            led_toggle(peat[0] if peat[2] == "R" else peat[1])
        time.sleep(0.5)
    led_off(S1[1]); led_off(S2[1]); led_off(S3[1]); led_off(S4[1])

# Bucle principal
try:
    all_off()
    print(f"Estado inicial GPIO{HEART_BUTTON_PIN}: {heart_button.value()}")
    while True:
        if heart_mode:
            all_off()
            while heart_mode and simulate_heart_rate():
                time.sleep_ms(10)
            heart_mode = False
        green, change = get_times()
        print(f"Verde:{green}s Cambio:{change}s")
        print("ESCENARIO A")
        escenario((S1_R, S1_Y, S1_G, "G"), (S2_R, S2_Y, S2_G, "R"), (S3_R, S3_Y, S3_G, "G"),
                 (S4_R, S4_Y, S4_G, "G"), (P1_R, P1_G, "G"), (P2_R, P2_G, "R"), green, change)
        print("ESCENARIO B")
        escenario((S1_R, S1_Y, S1_G, "R"), (S2_R, S2_Y, S2_G, "G"), (S3_R, S3_Y, S3_G, "R"),
                 (S4_R, S4_Y, S4_G, "R"), (P1_R, P1_G, "R"), (P2_R, P2_G, "G"), green, change)
except KeyboardInterrupt:
    all_off()
    print("Programa detenido")
except Exception as e:
    all_off()
    print(f"Error: {e}")