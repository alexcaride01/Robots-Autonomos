import asyncio
import math
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

# ---------------- CONFIGURACIÓN ---------------- #
x_goal, y_goal = 420, 300  # meta en cm
k_att = 0.05  # constante atractiva
k_rep = 3000  # constante repulsiva
d0 = 70  # radio de influencia repulsiva
k_tangent = 0.5  # CLAVE: Factor de fuerza tangencial para el rodeo (Aumentado para mejor giro)
v_crucero = 30  # velocidad de crucero (cm/s)
t_rampa = 5.0  # segundos para alcanzar velocidad de crucero
tolerancia = 10  # Umbral de llegada (cm) - Aumentado para parada más segura
dt = 0.1  # periodo de actualización (s)

# Inicialización del robot (Asegúrate de que el nombre sea correcto)
robot = Create3(Bluetooth("C3_UIEC_Grupo2"))


# ---------------- FUNCIONES AUXILIARES ---------------- #

def distancia_sensor(valor):
    """Convierte lectura IR en distancia (cm)."""
    try:
        return 632.19 / valor + 5.97 if valor > 0 else 999
    except Exception:
        return 999


async def get_pos(robot):
    """Obtiene la posición y heading, manejando el posible None."""
    pos = await robot.get_position()
    if pos is None:
        return None, None, None
    return pos.x, pos.y, pos.heading


# ---------------- CAMPOS POTENCIALES ---------------- #

def fuerza_atractiva(x, y):
    """Calcula la fuerza atractiva (lineal)."""
    dx = x_goal - x
    dy = y_goal - y
    return k_att * dx, k_att * dy


def fuerza_repulsiva(x, y, dist_ir, heading):
    """
    Calcula la fuerza repulsiva (inverso-cuadrática)
    con componente NORMAL y TANGENCIAL (k_tangent) para el rodeo.
    """
    Fx, Fy = 0, 0
    angulos = [-60, -40, -20, 0, 20, 40, 60]
    pesos = [0.7, 0.9, 1.0, 1.3, 1.0, 0.9, 0.7]

    for i, val in enumerate(dist_ir):
        d = distancia_sensor(val)
        if d < d0:
            # 1. Magnitud de la fuerza repulsiva (F_rep)
            mag = k_rep * (1 / d - 1 / d0) / (d ** 2)
            mag = min(mag, 10)

            ang_global = math.radians((heading + angulos[i]) % 360)

            # Vector unitario de repulsión (alejándose del obstáculo)
            # Fx_norm y Fy_norm son negativos para alejar

            # 2. Fuerza Normal (alejar)
            Fx_norm = -pesos[i] * mag * math.cos(ang_global)
            Fy_norm = -pesos[i] * mag * math.sin(ang_global)

            # 3. Fuerza Tangencial (girar)
            # Rotación de 90 grados a la izquierda para el vector normal: [x, y] -> [-y, x]
            Fx_tang = -Fy_norm * k_tangent
            Fy_tang = Fx_norm * k_tangent

            Fx += Fx_norm + Fx_tang
            Fy += Fy_norm + Fy_tang

    # Saturación global de la fuerza repulsiva total
    mag_rep = math.hypot(Fx, Fy)
    if mag_rep > 15:
        Fx *= 15 / mag_rep
        Fy *= 15 / mag_rep

    return Fx, Fy


# ---------------- CONTROL DE VELOCIDAD ---------------- #

def rampa_aceleracion(t, v_crucero, t_rampa):
    """Acelera suavemente hasta la velocidad de crucero."""
    if t < t_rampa:
        return v_crucero * (t / t_rampa)
    return v_crucero


def freno_suave(distancia_obj, distancia_meta, v_actual, min_dist=50, rango_meta=50):
    """
    Controla la reducción de velocidad por proximidad al obstáculo (obj)
    o por proximidad a la meta.
    """
    # 1. Freno por obstáculo (distancia_obj = dist_frente)
    if distancia_obj < min_dist:
        factor_obj = max(0.05, distancia_obj / min_dist)
        return v_actual * factor_obj

    # 2. Freno por objetivo (parada suave)
    if distancia_meta < rango_meta:
        # Freno lineal: factor = 0 (en meta) a 1 (en rango_meta)
        factor_meta = distancia_meta / rango_meta
        return v_actual * max(0.1, factor_meta)

    return v_actual


# ---------------- PILOTO PRINCIPAL ---------------- #

async def navegar(robot):
    print("🚗 Iniciando navegación con evasión reactiva...")

    tiempo_inicio = asyncio.get_event_loop().time()
    ang_prev = None
    modo_evasion = False
    tiempo_evasion = 0

    while True:
        x, y, heading = await get_pos(robot)

        if x is None:
            print("🛑 ERROR CRÍTICO: No se pudo obtener la posición del robot. Finalizando.")
            await robot.set_wheel_speeds(0, 0)
            return

        prox = (await robot.get_ir_proximity()).sensors

        dist_frente = distancia_sensor(prox[3])
        dist_meta = math.hypot(x_goal - x, y_goal - y)

        # 🟢 COMPROBACIÓN Y PARADA DE META (Corregido)
        if dist_meta < tolerancia:
            await robot.set_wheel_speeds(0, 0)
            await robot.set_lights_rgb(0, 255, 0)
            await robot.play_note(Note.C5, 0.6)
            print(f"🎯 Meta alcanzada en x={x:.1f}, y={y:.1f}.")
            break

        # Activar evasión si obstáculo muy cerca (Lógica Reactiva)
        if dist_frente < 30 and not modo_evasion:
            modo_evasion = True
            tiempo_evasion = asyncio.get_event_loop().time()
            print("⚠ Activando evasión reactiva...")

        # Modo evasión (Reactiva)
        if modo_evasion:
            tiempo_actual = asyncio.get_event_loop().time()
            if tiempo_actual - tiempo_evasion < 1.5:
                izquierda = distancia_sensor(prox[1])
                derecha = distancia_sensor(prox[5])
                if izquierda > derecha:
                    await robot.set_wheel_speeds(-10, 10)  # gira izquierda
                else:
                    await robot.set_wheel_speeds(10, -10)  # gira derecha
            elif tiempo_actual - tiempo_evasion < 2.5:
                await robot.set_wheel_speeds(20, 20)  # avanza
            else:
                modo_evasion = False
            await asyncio.sleep(dt)
            continue

            # Navegación normal (Campos de Potencial)
        Fx_att, Fy_att = fuerza_atractiva(x, y)
        Fx_rep, Fy_rep = fuerza_repulsiva(x, y, prox, heading)  # Ahora usa k_tangent
        Fx, Fy = Fx_att + Fx_rep, Fy_att + Fy_rep

        ang_obj = math.degrees(math.atan2(Fy, Fx))
        if ang_prev is None:
            ang_prev = ang_obj
        else:
            ang_obj = 0.8 * ang_prev + 0.2 * ang_obj
            ang_prev = ang_obj

        t_actual = asyncio.get_event_loop().time() - tiempo_inicio
        v_target = rampa_aceleracion(t_actual, v_crucero, t_rampa)

        # Aplicar freno por proximidad a meta/obstáculo
        v_target = freno_suave(dist_frente, dist_meta, v_target)

        # Control de la velocidad angular (w) - AUMENTADO PARA MEJOR GIRO
        error_ang = (ang_obj - heading + 540) % 360 - 180
        w = error_ang * 0.20

        v_left = v_target - w
        v_right = v_target + w

        v_left = max(min(v_left, v_crucero), -v_crucero)
        v_right = max(min(v_right, v_crucero), -v_crucero)

        await robot.set_wheel_speeds(v_left, v_right)
        await asyncio.sleep(dt)

        print(
            f"dist_meta={dist_meta:.1f} | dist_frente={dist_frente:.1f} | v_target={v_target:.1f} | error_ang={error_ang:.1f}")


# ---------------- EVENTO PRINCIPAL ---------------- #

@event(robot.when_play)
async def play(robot):
    await robot.reset_navigation()
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.C4, 0.4)
    await asyncio.sleep(0.5)
    await navegar(robot)


robot.play()