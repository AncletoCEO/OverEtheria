# Reproduce el cálculo de Envelope::step() de runtime/src/iop/spu2.cpp (líneas 43-52)
# para el release exponencial (ADSR2 bit 5) y muestra dónde se estanca el nivel.
#
# No es una corrida del runtime: es una transcripción exacta de la fórmula, usada para
# confirmar la aritmética mientras la captura en juego está bloqueada por el overlay de
# 0x154000 (ver docs/analysis/09-audio-spu2.md).
#
# Uso:  .\tools\python\python.exe -I scripts\spu2-envelope-check.py

def step(state, rate, decrease, exponential):
    shift = rate >> 2
    cycles = 1 << max(0, shift - 11)
    state[1] += 1
    if state[1] < cycles:
        return
    state[1] = 0
    delta = (-8 + (rate & 3) if decrease else 7 - (rate & 3)) << max(0, 11 - shift)
    if exponential and decrease:
        delta = int(delta * state[0] / 0x8000)  # C++ trunca hacia cero
    state[0] = max(0, min(0x7FFF, state[0] + delta))


def release(rate_low5, exponential, limit=200_000):
    state = [0x7FFF, 0]
    steps = 0
    while state[0] > 0 and steps < limit:
        step(state, rate_low5 << 2, True, exponential)
        steps += 1
    return state[0], steps


print(f"{'adsr2':>6} {'exp':>3} {'nivel final':>11} {'pasos':>10}")
for low in (0, 4, 8, 11, 12, 15):
    for exp in (False, True):
        level, steps = release(low, exp)
        print(f"0x{low:02X}   {str(exp):>3} {level:>11} {steps:>10}")

stalled = sum(1 for low in range(16) if release(low, True)[0] > 0)
print(f"\nrelease exponencial estancado (tasas 0..15): {stalled}/16")
print("el piso es 4095: int(-8 * level / 32768) == 0 para level < 4096")
print("voces por core: 24 -> el driver se queda sin slots tras 24 efectos de un disparo")
