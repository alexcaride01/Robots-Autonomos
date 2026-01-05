import asyncio
import math
import pandas as pd
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

# ---------------- CONFIGURACIÓN ---------------- #
k_att = 0.05  # constante atractiva
k_rep = 3000  # constante repulsiva
d0 = 70  # radio de influencia repulsiva
k_tangent = 0.5  # Factor de fuerza tangencial para el rodeo
v_crucero = 30  # velocidad de crucero (cm/s)
t_rampa = 5.0  # segundos para alcanzar velocidad de crucero
tolerancia = 10  # Umbral de llegada (cm)
dt = 0.1  # periodo de actualización (s)

# Inicialización del robot
robot = Create3(Bluetooth("C3_UIE_Grupo5"))

# Variables globales para navegación topológica
carta_navegacion = []
waypoint_actual = 0
x_goal, y_goal = 0, 0

# Transformación de coordenadas
x_offset_global = 0
y_offset_global = 0
theta_offset_global = 0


# ---------------- CARGA DE CARTA DE NAVEGACIÓN ---------------- #

def cargar_carta_navegacion():
    """Carga la carta de navegación desde el archivo Excel."""
    global carta_navegacion, x_offset_global, y_offset_global, theta_offset_global

    archivo = "convert.xlsx"

    try:
        df = pd.read_excel(archivo, header=1)
        print(f"📄 Carta de navegación cargada")

        carta_navegacion = []

        # Leer posición inicial (q_i)
        if 'x' in df.columns and 'y' in df.columns and 'theta' in df.columns:
            x_offset_global = float(df['x'].iloc[0])
            y_offset_global = float(df['y'].iloc[0])
            theta_offset_global = float(df['theta'].iloc[0])

            print(f"\n🌐 Sistema de coordenadas globales:")
            print(f"   Origen del robot (q_i): ({x_offset_global}, {y_offset_global}), θ={theta_offset_global}°")

        # Agregar waypoints intermedios
        if 'x.1' in df.columns and 'y.1' in df.columns:
            for idx, row in df.iterrows():
                if pd.notna(row['x.1']) and pd.notna(row['y.1']):
                    carta_navegacion.append({
                        'id': len(carta_navegacion),
                        'x_global': float(row['x.1']),
                        'y_global': float(row['y.1']),
                        'nombre': f'Waypoint_{idx + 1}'
                    })

        # Agregar posición final (q_f)
        if 'x.2' in df.columns and 'y.2' in df.columns:
            x_final = df['x.2'].iloc[0]
            y_final = df['y.2'].iloc[0]
            if pd.notna(x_final) and pd.notna(y_final):
                carta_navegacion.append({
                    'id': len(carta_navegacion),
                    'x_global': float(x_final),
                    'y_global': float(y_final),
                    'nombre': 'Destino (q_f)'
                })

        print(f"\n✅ {len(carta_navegacion)} waypoints cargados")
        for wp in carta_navegacion:
            print(f"   {wp['id']}: {wp['nombre']} → ({wp['x_global']:.1f}, {wp['y_global']:.1f})")

        return len(carta_navegacion) > 0

    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False


def transformar_global_a_local(x_global, y_global):
    """Transforma coordenadas del sistema global al sistema local del robot."""
    dx = x_global - x_offset_global
    dy = y_global - y_offset_global

    angulo_rotacion = math.radians(theta_offset_global - 90)

    x_local = dx * math.cos(-angulo_rotacion) - dy * math.sin(-angulo_rotacion)
    y_local = dx * math.sin(-angulo_rotacion) + dy * math.cos(-angulo_rotacion)

    return x_local, y_local


def obtener_siguiente_waypoint():
    """Obtiene el siguiente waypoint y lo transforma a coordenadas locales."""
    global waypoint_actual, x_goal, y_goal

    if waypoint_actual < len(carta_navegacion):
        wp = carta_navegacion[waypoint_actual]
        x_goal, y_goal = transformar_global_a_local(wp['x_global'], wp['y_global'])

        print(f"\n🎯 Navegando hacia: {wp['nombre']}")
        print(f"   Coord. globales: ({wp['x_global']:.1f}, {wp['y_global']:.1f})")
        print(f"   Coord. locales: ({x_goal:.1f}, {y_goal:.1f})")
        print(f"   Progreso: {waypoint_actual + 1}/{len(carta_navegacion)}")
        return True
    else:
        print("\n🏁 ¡Misión completada!")
        return False


# ---------------- FUNCIONES AUXILIARES ---------------- #

def distancia_sensor(valor):
    """Convierte lectura IR en distancia (cm)."""
    try:
        return 632.19 / valor + 5.97 if valor > 0 else 999
    except Exception:
        return 999


async def get_pos(robot):
    """Obtiene la posición y heading."""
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

            # 2. Fuerza Normal (alejar)
            Fx_norm = -pesos[i] * mag * math.cos(ang_global)
            Fy_norm = -pesos[i] * mag * math.sin(ang_global)

            # 3. Fuerza Tangencial (girar)
            # Rotación de 90 grados a la izquierda para el vector normal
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

async def navegar_a_waypoint(robot):
    """Navega hacia el waypoint actual usando campos potenciales con evasión reactiva."""
    print("🚗 Iniciando navegación con evasión reactiva...")
    tiempo_inicio = asyncio.get_event_loop().time()
    ang_prev = None
    modo_evasion = False
    tiempo_evasion = 0

    while True:
        x, y, heading = await get_pos(robot)

        if x is None:
            print("🛑 ERROR: No se pudo obtener la posición.")
            await robot.set_wheel_speeds(0, 0)
            return False

        prox = (await robot.get_ir_proximity()).sensors
        dist_frente = distancia_sensor(prox[3])
        dist_meta = math.hypot(x_goal - x, y_goal - y)

        # Llegada al waypoint
        if dist_meta < tolerancia:
            await robot.set_wheel_speeds(0, 0)
            await robot.set_lights_rgb(0, 255, 0)
            await robot.play_note(Note.C5, 0.6)
            print(f"✅ Waypoint alcanzado en x={x:.1f}, y={y:.1f}")
            await asyncio.sleep(1.0)
            return True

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

        # Aplicar freno por proximidad a meta/obstáculo
        v_target = freno_suave(dist_frente, dist_meta, v_target)

        # Control de la velocidad angular (w)
        error_ang = (ang_obj - heading + 540) % 360 - 180
        w = error_ang * 0.20

        v_left = v_target - w
        v_right = v_target + w

        v_left = max(min(v_left, v_crucero), -v_crucero)
        v_right = max(min(v_right, v_crucero), -v_crucero)

        await robot.set_wheel_speeds(v_left, v_right)
        await asyncio.sleep(dt)


async def mision_completa(robot):
    """Ejecuta la misión completa."""
    global waypoint_actual

    print("\n🚀 INICIANDO MISIÓN DE NAVEGACIÓN TOPOLÓGICA")

    if not cargar_carta_navegacion():
        print("❌ No se pudo cargar la carta de navegación. Abortando.")
        return

    waypoint_actual = 0
    while obtener_siguiente_waypoint():
        await robot.set_lights_rgb(0, 0, 255)
        exito = await navegar_a_waypoint(robot)
        if not exito:
            return
        waypoint_actual += 1

    print("\n🎉 ¡MISIÓN COMPLETADA!")
    await robot.set_lights_rgb(0, 255, 0)
    await robot.play_note(Note.C5, 0.3)
    await asyncio.sleep(0.2)
    await robot.play_note(Note.E5, 0.3)
    await asyncio.sleep(0.2)
    await robot.play_note(Note.G5, 0.5)


# ---------------- EVENTO PRINCIPAL ---------------- #

@event(robot.when_play)
async def play(robot):
    await robot.reset_navigation()
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.C4, 0.4)
    await asyncio.sleep(0.5)
    await mision_completa(robot)


robot.play()
