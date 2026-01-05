import asyncio
import math
import random
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

# ---------------- CONFIGURACIÓN ---------------- #
x_goal, y_goal = 420, 300  # meta en cm
k_att = 0.05  # constante atractiva
k_rep = 3000  # constante repulsiva
d0 = 70  # radio de influencia repulsiva
k_tangent = 0.5  # Factor de fuerza tangencial para el rodeo
v_crucero = 30  # velocidad de crucero (cm/s)
t_rampa = 5.0  # segundos para alcanzar velocidad de crucero
tolerancia = 10  # Umbral de llegada a meta final (cm)
tolerancia_escape = 25  # Umbral de llegada al punto de aproximación
dt = 0.1  # periodo de actualización (s)

# PARÁMETROS PARA DETECCIÓN DE CALLEJÓN SIN SALIDA
umbral_deadend_frente = 25  # distancia frontal para considerar bloqueo
umbral_deadend_lateral = 30  # distancia lateral para considerar bloqueo
tiempo_deadend_confirmacion = 0.8  # segundos para confirmar callejón
distancia_avance_escape = 100  # cm para avanzar en escape

# PARÁMETROS PUNTO DE APROXIMACIÓN (AJUSTADOS)
distancia_escape_x = 50  # Distancia en X (hacia atrás) - REDUCIDO
distancia_escape_y = 120  # Distancia en Y (LATERAL - PRINCIPAL) - AUMENTADO
variacion_y = 10  # Variación aleatoria en Y (±10 cm) - REDUCIDO

# PARÁMETROS DE FRENADO MEJORADOS
distancia_freno_inicio = 40  # inicio del frenado progresivo (cm)
distancia_freno_fuerte = 20  # frenado fuerte (cm)

# Inicialización del robot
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


def detectar_callejon_sin_salida(prox):
    """
    Detecta si el robot está en un callejón sin salida:
    obstáculos simultáneos en frente, izquierda y derecha.
    """
    dist_frente = distancia_sensor(prox[3])  # sensor central
    dist_izq = min(distancia_sensor(prox[0]), distancia_sensor(prox[1]))  # sensores izquierda
    dist_der = min(distancia_sensor(prox[5]), distancia_sensor(prox[6]))  # sensores derecha

    bloqueado_frente = dist_frente < umbral_deadend_frente
    bloqueado_izq = dist_izq < umbral_deadend_lateral
    bloqueado_der = dist_der < umbral_deadend_lateral

    return bloqueado_frente and bloqueado_izq and bloqueado_der


async def maniobra_escape(robot):
    """
    Ejecuta la maniobra de escape:
    1. DETIENE el robot completamente
    2. Enciende luz roja
    3. Gira 180 grados
    4. Avanza una distancia fija
    5. Genera punto de escape: POCO en X, MUCHO LATERAL (Y)
    6. Retorna coordenadas del punto de escape
    """
    print("¡CALLEJÓN SIN SALIDA DETECTADO! Ejecutando maniobra de escape...")

    # 1. DETENER COMPLETAMENTE EL ROBOT
    await robot.set_wheel_speeds(0, 0)
    await asyncio.sleep(0.5)
    print("Robot detenido.")

    # 2. LUZ ROJA DE ALERTA
    await robot.set_lights_rgb(255, 0, 0)
    await robot.play_note(Note.A4, 0.3)
    await asyncio.sleep(0.2)
    await robot.play_note(Note.A4, 0.3)
    await asyncio.sleep(0.3)

    # Obtener posición y orientación actual
    x_actual, y_actual, heading_actual = await get_pos(robot)
    if x_actual is None:
        print("⚠ Error obteniendo posición en escape. Abortando maniobra.")
        return None, None

    # Obtener información de sensores para decidir hacia qué lado moverse
    prox = (await robot.get_ir_proximity()).sensors
    dist_izq = min(distancia_sensor(prox[0]), distancia_sensor(prox[1]))
    dist_der = min(distancia_sensor(prox[5]), distancia_sensor(prox[6]))

    # Decidir lado con más espacio
    if dist_izq > dist_der:
        signo_lateral = 1  # Ir hacia la izquierda
        lado_txt = "IZQUIERDA"
    else:
        signo_lateral = -1  # Ir hacia la derecha
        lado_txt = "DERECHA"

    print(f"🔍 Espacios detectados - Izq: {dist_izq:.1f} cm, Der: {dist_der:.1f} cm")
    print(f"➡ Escapando hacia la {lado_txt}")

    # 3. GIRO DE 180 GRADOS
    print("🔄 Girando 180 grados...")
    await robot.turn_right(180)
    await asyncio.sleep(0.5)

    # 4. AVANZAR DISTANCIA FIJA
    print(f"⬆ Avanzando {distancia_avance_escape} cm...")
    await robot.move(distancia_avance_escape)
    await asyncio.sleep(0.5)

    # 5. GENERAR PUNTO DE ESCAPE: POCO EN X, MUCHO LATERAL
    # Calcular nuevo heading tras giro de 180°
    nuevo_heading = (heading_actual + 180) % 360
    angulo_heading_rad = math.radians(nuevo_heading)

    # Componente X (hacia atrás, PEQUEÑA - solo 50 cm)
    dx_escape_x = distancia_escape_x * math.cos(angulo_heading_rad)
    dy_escape_x = distancia_escape_x * math.sin(angulo_heading_rad)

    # Componente Y (LATERAL, PRINCIPAL - 120 cm ± variación)
    distancia_lateral = distancia_escape_y + random.uniform(-variacion_y, variacion_y)

    # Perpendicular al heading (90° a la derecha o izquierda según el espacio)
    angulo_perpendicular = math.radians((nuevo_heading + 90 * signo_lateral) % 360)
    dx_escape_y = distancia_lateral * math.cos(angulo_perpendicular)
    dy_escape_y = distancia_lateral * math.sin(angulo_perpendicular)

    # Obtener posición actual después del giro y avance
    x_nueva, y_nueva, _ = await get_pos(robot)
    if x_nueva is None:
        x_nueva, y_nueva = x_actual, y_actual

    # Calcular punto de escape final
    x_escape = x_nueva + dx_escape_x + dx_escape_y
    y_escape = y_nueva + dy_escape_x + dy_escape_y

    distancia_total = math.hypot(dx_escape_x + dx_escape_y, dy_escape_x + dy_escape_y)
    print(f"📍 Punto de escape generado: ({x_escape:.1f}, {y_escape:.1f}) a {distancia_total:.1f} cm")
    print(f"   └─ X (atrás): {distancia_escape_x} cm, Y (lateral): {distancia_lateral:.1f} cm hacia {lado_txt}")

    # Luz amarilla durante navegación al punto de escape
    await robot.set_lights_rgb(255, 255, 0)

    return x_escape, y_escape


# ---------------- CAMPOS POTENCIALES ---------------- #

def fuerza_atractiva(x, y, x_objetivo, y_objetivo, en_modo_escape):
    """
    Calcula la fuerza atractiva hacia un objetivo.
    Aumenta la fuerza cuando está en modo escape para asegurar convergencia.
    """
    dx = x_objetivo - x
    dy = y_objetivo - y

    # Aumentar fuerza atractiva en modo escape para evitar orbitar
    k_att_actual = k_att * 3.0 if en_modo_escape else k_att

    return k_att_actual * dx, k_att_actual * dy


def fuerza_repulsiva(x, y, dist_ir, heading):
    """
    Calcula la fuerza repulsiva con componente normal y tangencial.
    """
    Fx, Fy = 0, 0
    angulos = [-60, -40, -20, 0, 20, 40, 60]
    pesos = [0.7, 0.9, 1.0, 1.3, 1.0, 0.9, 0.7]

    for i, val in enumerate(dist_ir):
        d = distancia_sensor(val)
        if d < d0:
            mag = k_rep * (1 / d - 1 / d0) / (d ** 2)
            mag = min(mag, 10)

            ang_global = math.radians((heading + angulos[i]) % 360)

            # Fuerza Normal (alejar)
            Fx_norm = -pesos[i] * mag * math.cos(ang_global)
            Fy_norm = -pesos[i] * mag * math.sin(ang_global)

            # Fuerza Tangencial (girar)
            Fx_tang = -Fy_norm * k_tangent
            Fy_tang = Fx_norm * k_tangent

            Fx += Fx_norm + Fx_tang
            Fy += Fy_norm + Fy_tang

    # Saturación global
    mag_rep = math.hypot(Fx, Fy)
    if mag_rep > 15:
        Fx *= 15 / mag_rep
        Fy *= 15 / mag_rep

    return Fx, Fy


# ---------------- CONTROL DE VELOCIDAD MEJORADO ---------------- #

def rampa_aceleracion(t, v_crucero, t_rampa):
    """Acelera suavemente hasta la velocidad de crucero."""
    if t < t_rampa:
        return v_crucero * (t / t_rampa)
    return v_crucero


def freno_progresivo(distancia_obj, distancia_meta, v_actual):
    """
    Control de frenado progresivo mejorado:
    - Frena gradualmente al acercarse a obstáculos
    - Frena al acercarse a la meta
    """
    v_resultado = v_actual

    # FRENADO POR OBSTÁCULO (Progresivo)
    if distancia_obj < distancia_freno_inicio:
        if distancia_obj < distancia_freno_fuerte:
            # Frenado fuerte (< 20 cm)
            factor_obj = max(0.1, distancia_obj / distancia_freno_fuerte)
        else:
            # Frenado gradual (20-40 cm)
            factor_obj = 0.3 + 0.7 * ((distancia_obj - distancia_freno_fuerte) /
                                      (distancia_freno_inicio - distancia_freno_fuerte))
        v_resultado = v_actual * factor_obj

    # FRENADO POR META
    if distancia_meta < 50:
        factor_meta = max(0.15, distancia_meta / 50)
        v_resultado = min(v_resultado, v_actual * factor_meta)

    return v_resultado


# ---------------- PILOTO PRINCIPAL ---------------- #

async def navegar_con_escape(robot):
    """
    Navegación principal con detección y escape de callejones sin salida.
    """
    print("🚗 Iniciando navegación con evasión reactiva y escape de mínimos locales...")

    tiempo_inicio = asyncio.get_event_loop().time()
    ang_prev = None

    # Variables para detección de callejón sin salida
    tiempo_inicio_deadend = None

    # Objetivo actual (inicialmente la meta final)
    x_objetivo, y_objetivo = x_goal, y_goal
    en_modo_escape = False

    while True:
        x, y, heading = await get_pos(robot)

        if x is None:
            print("🛑 ERROR CRÍTICO: No se pudo obtener la posición del robot. Finalizando.")
            await robot.set_wheel_speeds(0, 0)
            return

        prox = (await robot.get_ir_proximity()).sensors
        dist_frente = distancia_sensor(prox[3])
        dist_meta_final = math.hypot(x_goal - x, y_goal - y)
        dist_objetivo_actual = math.hypot(x_objetivo - x, y_objetivo - y)

        # 🟢 COMPROBACIÓN DE META FINAL
        if dist_meta_final < tolerancia and not en_modo_escape:
            await robot.set_wheel_speeds(0, 0)
            await robot.set_lights_rgb(0, 255, 0)
            await robot.play_note(Note.C5, 0.6)
            print(f"🎯 Meta final alcanzada en x={x:.1f}, y={y:.1f}.")
            break

        # 🟡 COMPROBACIÓN DE PUNTO DE ESCAPE ALCANZADO
        if en_modo_escape and dist_objetivo_actual < tolerancia_escape:
            print("✅ Punto de escape alcanzado. Retomando navegación hacia meta final.")
            x_objetivo, y_objetivo = x_goal, y_goal
            en_modo_escape = False
            await robot.set_lights_rgb(0, 0, 255)  # Volver a luz azul
            tiempo_inicio = asyncio.get_event_loop().time()  # Resetear tiempo para rampa

        # 🚨 DETECCIÓN DE CALLEJÓN SIN SALIDA
        if detectar_callejon_sin_salida(prox) and not en_modo_escape:
            if tiempo_inicio_deadend is None:
                tiempo_inicio_deadend = asyncio.get_event_loop().time()
                print("⚠ Posible callejón sin salida detectado...")
            else:
                tiempo_actual = asyncio.get_event_loop().time()

                # Confirmar callejón sin salida después del tiempo de confirmación
                if tiempo_actual - tiempo_inicio_deadend > tiempo_deadend_confirmacion:

                    # EJECUTAR MANIOBRA DE ESCAPE
                    x_escape, y_escape = await maniobra_escape(robot)

                    if x_escape is not None:
                        x_objetivo, y_objetivo = x_escape, y_escape
                        en_modo_escape = True
                        tiempo_inicio_deadend = None
                        tiempo_inicio = asyncio.get_event_loop().time()  # Resetear para rampa
                        continue
        else:
            # Resetear detección si ya no hay bloqueo
            tiempo_inicio_deadend = None

        # 🔵 NAVEGACIÓN NORMAL (Campos de Potencial)
        Fx_att, Fy_att = fuerza_atractiva(x, y, x_objetivo, y_objetivo, en_modo_escape)
        Fx_rep, Fy_rep = fuerza_repulsiva(x, y, prox, heading)
        Fx, Fy = Fx_att + Fx_rep, Fy_att + Fy_rep

        ang_obj = math.degrees(math.atan2(Fy, Fx))
        if ang_prev is None:
            ang_prev = ang_obj
        else:
            ang_obj = 0.8 * ang_prev + 0.2 * ang_obj
            ang_prev = ang_obj

        t_actual = asyncio.get_event_loop().time() - tiempo_inicio
        v_target = rampa_aceleracion(t_actual, v_crucero, t_rampa)

        # Aplicar frenado progresivo mejorado
        v_target = freno_progresivo(dist_frente, dist_objetivo_actual, v_target)

        # Control angular
        error_ang = (ang_obj - heading + 540) % 360 - 180
        w = error_ang * 0.20

        v_left = v_target - w
        v_right = v_target + w

        # Limitar velocidades
        v_left = max(min(v_left, v_crucero), -v_crucero)
        v_right = max(min(v_right, v_crucero), -v_crucero)

        await robot.set_wheel_speeds(v_left, v_right)
        await asyncio.sleep(dt)

        modo_txt = "ESCAPE" if en_modo_escape else "NORMAL"
        print(
            f"[{modo_txt}] dist_obj={dist_objetivo_actual:.1f} | "
            f"dist_frente={dist_frente:.1f} | v={v_target:.1f} | err_ang={error_ang:.1f}"
        )


# ---------------- EVENTO PRINCIPAL ---------------- #

@event(robot.when_play)
async def play(robot):
    await robot.reset_navigation()
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.C4, 0.4)
    await asyncio.sleep(0.5)
    await navegar_con_escape(robot)


robot.play()