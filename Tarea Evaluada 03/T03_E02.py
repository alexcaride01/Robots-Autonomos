import asyncio
import math
import json
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth("C3_UIEC_Grupo2"))


async def get_position_mem(robot):
    pos = await robot.get_position()
    return type('Position', (), {'x': pos.x, 'y': pos.y, 'heading': pos.heading})


def cargar_mapa_entorno(archivo="T03_Entorno.json"):
    """Carga el mapa del entorno desde el archivo JSON."""
    try:
        with open(archivo, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"  Archivo {archivo} no encontrado.")
        return []


def calcular_giro_optimo(lugar_actual):
    """
    Determina el giro óptimo basándose en la información del entorno.
    Retorna: 'izquierda', 'derecha' o None (si está bloqueado)
    """
    hay_obst_izq = lugar_actual.get("hay_obstaculo_izq", False)
    hay_obst_der = lugar_actual.get("hay_obstaculo_der", False)
    dist_izq = lugar_actual.get("obstaculo_izq", 999)
    dist_der = lugar_actual.get("obstaculo_der", 999)

    # Si ambos lados bloqueados, no hay salida
    if hay_obst_izq and hay_obst_der:
        return None

    # Si solo un lado está libre, girar hacia ese lado
    if not hay_obst_izq and hay_obst_der:
        return 'izquierda'
    if hay_obst_der and not hay_obst_izq:
        return 'izquierda'
    if not hay_obst_der and hay_obst_izq:
        return 'derecha'

    # Si ambos lados libres, elegir el de mayor espacio
    if dist_izq > dist_der:
        return 'izquierda'
    else:
        return 'derecha'


async def navegar_a_punto(robot, x_objetivo, y_objetivo):
    """Navega directamente a un punto objetivo."""
    pos_actual = await robot.get_position()

    # Calcular distancia y ángulo al objetivo
    dx = x_objetivo - pos_actual.x
    dy = y_objetivo - pos_actual.y
    distancia = math.sqrt(dx ** 2 + dy ** 2)
    angulo_objetivo = math.degrees(math.atan2(dy, dx))

    # Calcular giro necesario
    angulo_actual = pos_actual.heading
    diferencia_angulo = angulo_objetivo - angulo_actual

    # Normalizar ángulo entre -180 y 180
    while diferencia_angulo > 180:
        diferencia_angulo -= 360
    while diferencia_angulo < -180:
        diferencia_angulo += 360

    # Girar hacia el objetivo
    if abs(diferencia_angulo) > 5:  # Tolerancia de 5 grados
        if diferencia_angulo > 0:
            await robot.turn_left(abs(diferencia_angulo))
        else:
            await robot.turn_right(abs(diferencia_angulo))

    # Avanzar hacia el objetivo con velocidad 5 cm/s
    await robot.set_wheel_speeds(5, 5)
    tiempo_movimiento = distancia / 5  # distancia / velocidad
    await asyncio.sleep(tiempo_movimiento)
    await robot.set_wheel_speeds(0, 0)


@event(robot.when_play)
async def main(robot):
    # Cargar información del entorno
    mapa_entorno = cargar_mapa_entorno()

    if not mapa_entorno:
        print("No se pudo cargar el mapa del entorno.")
        return

    print(f"Mapa cargado: {len(mapa_entorno)} puntos de interés")

    # Reset de navegación
    await robot.reset_navigation()

    # Señal luminosa azul inicio
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.G4, 0.5)

    # Mostrar posición inicial
    pose = await robot.get_position()
    print(f"Posición inicial: x={pose.x:.2f}, y={pose.y:.2f}, θ={pose.heading:.2f}")

    distancia_total = 0.0
    pos_anterior = await get_position_mem(robot)

    # Recorrer los puntos del mapa de forma optimizada
    for i, lugar in enumerate(mapa_entorno):
        print(f"\nPunto {i + 1}/{len(mapa_entorno)}")

        # Señal azul durante navegación (inspección)
        await robot.set_lights_rgb(0, 0, 255)

        # Navegar directamente al punto
        await navegar_a_punto(robot, lugar["x"], lugar["y"])

        # Luz roja al frenar
        await robot.set_lights_rgb(255, 0, 0)

        await robot.wait(1)

        # Calcular distancia recorrida
        pos_actual = await get_position_mem(robot)
        dx = pos_actual.x - pos_anterior.x
        dy = pos_actual.y - pos_anterior.y
        distancia_segmento = math.sqrt(dx ** 2 + dy ** 2)
        distancia_total += distancia_segmento

        print(f"  Posición: ({pos_actual.x:.2f}, {pos_actual.y:.2f})")
        print(f"  Distancia segmento: {distancia_segmento:.2f} cm")
        print(f"  Distancia total: {distancia_total:.2f} cm")

        # Determinar giro óptimo usando la información del mapa
        direccion_giro = calcular_giro_optimo(lugar)

        if direccion_giro is None:
            # Punto final: bloqueado por ambos lados
            print("  Sin salida - Fin del recorrido")
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.C4, 0.8)
            break

        # Señal azul antes de girar
        await robot.set_lights_rgb(0, 0, 255)
        await robot.play_note(Note.E4, 0.3)

        # Ejecutar giro optimizado
        if direccion_giro == 'izquierda':
            print(f"  Girando IZQUIERDA (espacio: {lugar['obstaculo_izq']:.1f} cm)")
            await robot.turn_left(90)
        else:
            print(f"  Girando DERECHA (espacio: {lugar['obstaculo_der']:.1f} cm)")
            await robot.turn_right(90)

        pos_anterior = pos_actual

        # Pequeña pausa entre puntos
        await asyncio.sleep(0.2)

    # Fin del recorrido
    await robot.set_lights_rgb(0, 255, 0)
    await robot.play_note(Note.A4, 1.0)

    print("\n" + "=" * 50)
    print("RECORRIDO OPTIMIZADO COMPLETADO")
    print("=" * 50)
    print(f"Distancia total recorrida: {distancia_total:.2f} cm")
    print(f"Puntos visitados: {len(mapa_entorno)}")

    # Comparar con el recorrido original
    if mapa_entorno:
        distancia_original = mapa_entorno[-1]["distancia_total"]
        ahorro = distancia_original - distancia_total
        porcentaje = (ahorro / distancia_original) * 100 if distancia_original > 0 else 0
        print(f"Distancia original: {distancia_original:.2f} cm")
        print(f"Ahorro: {ahorro:.2f} cm ({porcentaje:.1f}%)")


robot.play()