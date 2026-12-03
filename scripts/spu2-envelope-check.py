# Reproduce el cálculo de Envelope::step() de runtime/src/iop/spu2.cpp (líneas 43-58)
# para el release exponencial (ADSR2 bit 5) y muestra dónde se estanca el nivel.
#
# La primera tabla es el comportamiento sin el cruce por cero (issue #16): el nivel queda
# en 4095 y la voz no vuelve a kOff. La segunda aplica el paso mínimo hacia cero del fix y
# comprueba que todas las tasas terminan en 0.
#
# No es una corrida del runtime: es una transcripción exacta de la fórmula. La confirmación
# en juego está en docs/analysis/09-audio-spu2.md.
#
# Uso:  .\tools\python\python.exe -I scripts\spu2-envelope-check.py

def step(state, rate, decrease, exponential, floor):
    shift = rate >> 2
    cycles = 1 << max(0, shift - 11)
    state[1] += 1
    if state[1] < cycles:
        return
    state[1] = 0
    delta = (-8 + (rate & 3) if decrease else 7 - (rate & 3)) << max(0, 11 - shift)
    if exponential and decrease:
        delta = int(delta * state[0] / 0x8000)  # C++ trunca hacia cero
        if floor and delta == 0:
            delta = -1
    state[0] = max(0, min(0x7FFF, state[0] + delta))


def release(rate_low5, exponential, floor=False, limit=200_000):
    state = [0x7FFF, 0]
    steps = 0
    while state[0] > 0 and steps < limit:
        step(state, rate_low5 << 2, True, exponential, floor)
        steps += 1
    return state[0], steps


# Los releases lentos (tasas altas) tardan más muestras en bajar desde 32767: se les da
# más margen solo a la tabla con fix, que es la que debe terminar en 0.
LIMIT = {False: 200_000, True: 2_000_000}

for title, floor in (("sin cruce por cero (antes)", False), ("con paso mínimo (fix)", True)):
    print(title)
    print(f"{'adsr2':>6} {'exp':>3} {'nivel final':>11} {'pasos':>10}")
    for low in (0, 4, 8, 11, 12, 15):
        for exp in (False, True):
            level, steps = release(low, exp, floor, LIMIT[floor])
            print(f"0x{low:02X}   {str(exp):>3} {level:>11} {steps:>10}")
    print()

stalled = sum(1 for low in range(16) if release(low, True, False)[0] > 0)
fixed = sum(1 for low in range(16) if release(low, True, True, LIMIT[True])[0] > 0)
print(f"release exponencial sin fix, estancado (tasas 0..15): {stalled}/16")
print(f"release exponencial con fix, sin llegar a 0:          {fixed}/16")
print("voces por core: 24 -> sin fix, 24 efectos de un disparo agotan el chip")
