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


def distancia_sensor(valor):
    """Convierte la lectura del sensor IR en distancia (cm)."""
    try:
        if valor > 0:
            return 632.19 / valor + 5.97
        else:
            return 999  # sin detección
    except Exception:
        return 999


def procesar_lado(grupo, umbral=50):
    """
    Devuelve el promedio de distancia si hay obstáculos,
    o 'libre' si todos los sensores superan el umbral.
    """
    distancias = [distancia_sensor(v) for v in grupo]

    return sum(distancias) / len(distancias)


@event(robot.when_play)
async def main(robot):
    # a) Reset de navegación
    await robot.reset_navigation()

    # b) Señal luminosa azul y sonido de inicio
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.C4, 0.5)

    # c) Mostrar posición inicial
    pose = await robot.get_position()
    print(f"Posición inicial: x={pose.x:.2f}, y={pose.y:.2f}, θ={pose.heading:.2f}")

    # Inicializar variables
    posicion_anterior = await get_position_mem(robot)
    distancia_total = 0.0
    lugares_visitados = []

    # d) Movimiento recto a 5 cm/s
    await robot.set_wheel_speeds(5, 5)
    contiuar = True

    while contiuar:
        prox = (await robot.get_ir_proximity()).sensors
        dist_central = distancia_sensor(prox[3])

        if dist_central <= 15:
            # Detenerse frente a obstáculo
            await robot.set_wheel_speeds(0, 0)
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.5)

            # Calcular distancia recorrida
            posicion_actual = await get_position_mem(robot)
            dx = posicion_actual.x - posicion_anterior.x
            dy = posicion_actual.y - posicion_anterior.y
            distancia_segmento = math.sqrt(dx ** 2 + dy ** 2)
            distancia_total += distancia_segmento

            # Agrupamos sensores laterales
            grupo_izq = [prox[0], prox[1], prox[2]]
            grupo_der = [prox[4], prox[5], prox[6]]
            dist_izq = sum(distancia_sensor(v) for v in grupo_izq) / len(grupo_izq)
            dist_der = sum(distancia_sensor(v) for v in grupo_der) / len(grupo_der)

            # Guardamos lugar visitado
            lugar = {
                "x": posicion_actual.x,
                "y": posicion_actual.y,
                "heading": posicion_actual.heading,
                "obstaculo_izq": dist_izq,
                "obstaculo_der": dist_der,
                "hay_obstaculo_izq": dist_izq <= 25,
                "hay_obstaculo_der": dist_der <= 25,
                "obstaculo_frente": dist_central,
                "distancia_segmento": distancia_segmento,
                "distancia_total": distancia_total
            }
            lugares_visitados.append(lugar)

            # Guardar en fichero tras cada obstáculo
            with open("T03_Entorno.json", "w") as f:
                json.dump(lugares_visitados, f, indent=4)

            # Comprobamos si está encerrado por ambos lados
            if dist_izq <= 25 and dist_der <= 25:
                print("\nObstáculos a ambos lados: fin del recorrido.")
                await robot.set_lights_rgb(0, 255, 0)
                await robot.play_note(Note.A4, 0.8)
                contiuar = False
                break

            # Señal azul para indicar fin de inspección
            await robot.set_lights_rgb(0, 0, 255)
            await robot.play_note(Note.C5, 0.3)

            # Decidir giro
            if dist_izq > dist_der:
                await robot.turn_left(90)
                print("Girando IZQUIERDA (mayor espacio)")
            else:
                await robot.turn_right(90)
                print("Girando DERECHA (mayor espacio)")

            await robot.set_wheel_speeds(5, 5)
            posicion_anterior = posicion_actual

        await asyncio.sleep(0.1)

    print("\n🔚 Fin del recorrido")
    print(f"Distancia total recorrida: {distancia_total:.2f} cm")
    print(f"Lugares visitados: {len(lugares_visitados)}")
    print("Archivo T03_Entorno.json generado.")


robot.play()