"""
PRM01_P01.py - CORREGIDO (MOVIMIENTO ESTABLE + VELOCIDAD DE CRUCERO + SIN AJUSTE FINAL)
Navegación Geométrica con Campo de Potencial Atractivo
iRobot Create 3 - Práctica Robots Móviles 01

Correcciones mínimas:
- Escalado de velocidad aumentado (0.04 * F_mag + MIN_SPEED)
- Penalización angular más suave
- Eliminada FASE 2 (ajuste de orientación final)
- Orientación inicial mientras avanza (sin giro sobre sí mismo)
"""

from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note
import math
import time

# ============================================================================
# CONFIGURACIÓN DE PARÁMETROS
# ============================================================================

GOAL_X = 3.0
GOAL_Y = -4.2
GOAL_THETA = 270.0

POTENTIAL_TYPE = 1

K_ATRAC = 2.0
K_ATRAC_THETA = 0.5
MAX_SPEED = 20
MIN_SPEED = 3
DISTANCE_THRESHOLD = 5
THETA_THRESHOLD = 5.0
D_SAT = 100

WHEEL_BASE = 23.5

# ============================================================================
# VARIABLES GLOBALES
# ============================================================================

current_x = 0.0
current_y = 0.0
current_theta = 0.0
initial_x = 0.0
initial_y = 0.0
initial_theta = 0.0
mission_complete = False
prev_left_speed = 0
prev_right_speed = 0
ACCEL_ALPHA = 0.1  # antes 0.2 → más suave

# ============================================================================
# FUNCIONES DE POTENCIAL Y NAVEGACIÓN
# ============================================================================

def potential_quadratic(rho):
    return K_ATRAC * rho

def potential_linear_saturated(rho):
    if rho <= D_SAT:
        return K_ATRAC * rho
    else:
        return K_ATRAC * D_SAT

def potential_exponential(rho):
    alpha = 0.01
    return K_ATRAC * 100 * (1 - math.exp(-alpha * rho))

def calculate_distance_to_goal():
    goal_x_cm = GOAL_X * 100
    goal_y_cm = GOAL_Y * 100
    dx = goal_x_cm - current_x
    dy = goal_y_cm - current_y
    return math.sqrt(dx**2 + dy**2)

def calculate_angle_to_goal():
    goal_x_cm = GOAL_X * 100
    goal_y_cm = GOAL_Y * 100
    dx = goal_x_cm - current_x
    dy = goal_y_cm - current_y
    return math.degrees(math.atan2(dy, dx))

def calculate_theta_error():
    error = GOAL_THETA - current_theta
    while error > 180:
        error -= 360
    while error < -180:
        error += 360
    return error

def calculate_attractive_force():
    rho = calculate_distance_to_goal()
    if rho < 1.0:
        return 0.0, 0.0

    if POTENTIAL_TYPE == 1:
        force_mag = potential_quadratic(rho)
    elif POTENTIAL_TYPE == 2:
        force_mag = potential_linear_saturated(rho)
    elif POTENTIAL_TYPE == 3:
        force_mag = potential_exponential(rho)
    else:
        force_mag = potential_quadratic(rho)

    goal_x_cm = GOAL_X * 100
    goal_y_cm = GOAL_Y * 100
    dx = goal_x_cm - current_x
    dy = goal_y_cm - current_y
    F_x = force_mag * (dx / rho)
    F_y = force_mag * (dy / rho)
    return F_x, F_y

def force_to_velocity(F_x, F_y):
    F_mag = math.sqrt(F_x**2 + F_y**2)
    desired_heading = math.degrees(math.atan2(F_y, F_x))
    heading_error = desired_heading - current_theta
    while heading_error > 180:
        heading_error -= 360
    while heading_error < -180:
        heading_error += 360

    # === Ajustado para alcanzar velocidad máxima ===
    speed = 0.04 * F_mag + MIN_SPEED
    speed = max(MIN_SPEED, min(speed, MAX_SPEED))

    # Penalización angular más suave
    if abs(heading_error) > 100:
        speed *= 0.4
    elif abs(heading_error) > 60:
        speed *= 0.7
    elif abs(heading_error) > 30:
        speed *= 0.9

    return speed, heading_error

# ============================================================================
# EVENTOS Y CONTROL DEL ROBOT
# ============================================================================

robot = Create3(Bluetooth(name="C3_UIEC_Grupo2"))

@event(robot.when_play)
async def play(robot):
    global current_x, current_y, current_theta
    global initial_x, initial_y, initial_theta
    global mission_complete, prev_left_speed, prev_right_speed

    await robot.play_note(Note.A5, 0.2)

    print("\n" + "=" * 60)
    print("NAVEGACIÓN CON CAMPO DE POTENCIAL ATRACTIVO - SIN AJUSTE FINAL")
    print("=" * 60)

    potential_names = {1: "Cuadrático", 2: "Lineal Saturado", 3: "Exponencial"}
    print(f"\nTipo de Potencial: {potential_names.get(POTENTIAL_TYPE, 'Desconocido')}")
    print(f"Objetivo Posición: x={GOAL_X:.2f}m, y={GOAL_Y:.2f}m")
    print(f"Objetivo Orientación: θ={GOAL_THETA:.1f}°")
    print(f"K_ATRAC = {K_ATRAC}, MAX_SPEED = {MAX_SPEED} cm/s")
    print("\nIniciando en 2 segundos...\n")
    await robot.wait(2)

    await robot.reset_navigation()
    position = await robot.get_position()
    initial_x = position.x
    initial_y = position.y
    initial_theta = position.heading
    current_x = initial_x
    current_y = initial_y
    current_theta = initial_theta

    mission_complete = False
    prev_left_speed = 0
    prev_right_speed = 0
    iteration = 0

    print(f"Posición inicial: x={current_x:.1f}cm, y={current_y:.1f}cm, θ={current_theta:.1f}°\n")

    # ---------------------------------------------------------------
    # ETAPA: ORIENTACIÓN INICIAL HACIA EL OBJETIVO (AVANZANDO)
    # ---------------------------------------------------------------
    desired_angle = calculate_angle_to_goal()
    heading_error = desired_angle - current_theta
    while heading_error > 180:
        heading_error -= 360
    while heading_error < -180:
        heading_error += 360

    print(f"Orientando al objetivo avanzando... (error inicial: {heading_error:.1f}°)")

    while abs(heading_error) > 10:
        # Avanza lentamente mientras corrige el ángulo
        base_speed = 5  # cm/s, avance suave
        angular_speed = 0.2 * heading_error  # proporcional suave
        angular_speed = max(-base_speed * 0.6, min(base_speed * 0.6, angular_speed))

        left_speed = base_speed - angular_speed
        right_speed = base_speed + angular_speed

        await robot.set_wheel_speeds(int(left_speed), int(right_speed))
        await robot.wait(0.1)

        position = await robot.get_position()
        current_theta = position.heading
        current_x = position.x
        current_y = position.y

        desired_angle = calculate_angle_to_goal()
        heading_error = desired_angle - current_theta
        while heading_error > 180:
            heading_error -= 360
        while heading_error < -180:
            heading_error += 360

        # Si ya está bien orientado o cerca del objetivo, detener
        if calculate_distance_to_goal() < DISTANCE_THRESHOLD:
            break

    await robot.set_wheel_speeds(0, 0)
    print("Orientación inicial completada (mientras avanzaba).\n")

    print("FASE ÚNICA: Navegando a posición objetivo...")
    print("-" * 60)

    # ---------------------------------------------------------------
    # FASE ÚNICA: Movimiento hacia la posición objetivo
    # ---------------------------------------------------------------
    while not mission_complete:
        iteration += 1
        position = await robot.get_position()
        current_x = position.x
        current_y = position.y
        current_theta = position.heading
        distance = calculate_distance_to_goal()

        if distance < DISTANCE_THRESHOLD:
            position = await robot.get_position()
            current_x = position.x
            current_y = position.y
            current_theta = position.heading
            distance = calculate_distance_to_goal()

            print(f"\n{'=' * 60}")
            print("¡POSICIÓN OBJETIVO ALCANZADA!")
            print(f"Distancia final: {distance:.1f} cm")
            print(f"Posición final: x={current_x:.1f}cm, y={current_y:.1f}cm")
            print(f"Orientación final: {current_theta:.1f}°")
            print(f"{'=' * 60}")
            await robot.set_wheel_speeds(0, 0)
            await robot.play_note(Note.E6, 0.3)
            await robot.wait(0.1)
            await robot.play_note(Note.G6, 0.3)
            await robot.wait(0.1)
            await robot.play_note(Note.C7, 0.5)
            mission_complete = True
            break

        F_x, F_y = calculate_attractive_force()
        F_mag = math.sqrt(F_x**2 + F_y**2)
        speed, heading_error = force_to_velocity(F_x, F_y)

        K_angular = 0.35
        angular_component = K_angular * heading_error
        angular_component = max(-speed * 0.5, min(speed * 0.5, angular_component))

        desired_left = speed - angular_component
        desired_right = speed + angular_component

        left_speed = prev_left_speed + ACCEL_ALPHA * (desired_left - prev_left_speed)
        right_speed = prev_right_speed + ACCEL_ALPHA * (desired_right - prev_right_speed)

        prev_left_speed = left_speed
        prev_right_speed = right_speed

        await robot.set_wheel_speeds(int(left_speed), int(right_speed))

        if iteration % 5 == 0:
            print(f"[{iteration:3d}] Dist: {distance:6.1f}cm | "
                  f"Fuerza: {F_mag:6.1f} | "
                  f"Vel: {speed:5.1f} cm/s | "
                  f"Err°: {heading_error:6.1f}° | "
                  f"Ruedas: L={int(left_speed):3d} R={int(right_speed):3d}")

        await robot.wait(0.1)

        if iteration > 500:
            print("\n⚠ TIMEOUT en navegación. Finalizando...")
            mission_complete = True
            break

    await robot.set_wheel_speeds(0, 0)
    print("\n¡MISIÓN COMPLETADA!")

@event(robot.when_touched, [True, True])
async def when_both_touched(robot):
    global mission_complete
    print("\n¡EMERGENCIA! Bumpers presionados. Deteniendo...")
    await robot.set_wheel_speeds(0, 0)
    await robot.play_note(Note.A3, 0.5)
    mission_complete = True

# ============================================================================
# EJECUCIÓN PRINCIPAL
# ============================================================================

if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("PRM01_P01.py - NAVEGACIÓN CON CAMPOS DE POTENCIAL (SIN AJUSTE FINAL + ORIENTACIÓN SUAVE)")
    print("=" * 60)
    print("\nEsperando conexión con el robot...")
    robot.play()
