import asyncio
import math
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth("C3_UIEC_Grupo2"))

async def get_position_mem(robot):
    pos = await robot.get_position()
    return type('Position', (), {'x': pos.x, 'y': pos.y, 'heading': pos.heading})

def distancia_sensor(valor):
    try:
        if valor > 0:
            return 632.19 / valor + 5.97
        else:
            return 999
    except Exception:
        return 999


@event(robot.when_play)
async def main(robot):
    # a) Reset de navegación
    await robot.reset_navigation()

    # b) Señal luminosa AZUL y sonido (inicio)
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.C4, 0.5)

    # c) Mostrar posición inicial
    pose = await robot.get_position()
    print(f"Posición inicial: x={pose.x:.2f}, y={pose.y:.2f}, θ={pose.heading:.2f}")

    posicion_anterior = await get_position_mem(robot)
    distancia_total = 0.0

    # d) Movimiento recto a 5 cm/s
    await robot.set_wheel_speeds(5, 5)

    contiuar = True
    bucle = 0

    while contiuar:
        prox = (await robot.get_ir_proximity()).sensors
        dist_central = distancia_sensor(prox[3])

        if dist_central <= 15:
            await robot.set_wheel_speeds(0, 0)
            print(f"\nDistancia central: {dist_central:.2f}")

            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.5)

            posicion_actual = await get_position_mem(robot)
            dx = posicion_actual.x - posicion_anterior.x
            dy = posicion_actual.y - posicion_anterior.y
            distancia_segmento = math.sqrt(dx*2 + dy*2)
            distancia_total += distancia_segmento

            print(f"\nSegmento recorrido: {distancia_segmento:.2f} cm")
            print(f"Distancia total acumulada: {distancia_total:.2f} cm")

            posicion_anterior = posicion_actual

            # Señal Amarilla inspección
            await robot.set_lights_rgb(255, 255, 0)
            await robot.play_note(Note.C5, 0.3)
            await robot.wait(1)

            # --- Agrupamos sensores laterales ---
            grupo_izq = [prox[0], prox[1], prox[2]]
            grupo_der = [prox[4], prox[5], prox[6]]
            dist_izq = sum(distancia_sensor(v) for v in grupo_izq) / len(grupo_izq)
            dist_der = sum(distancia_sensor(v) for v in grupo_der) / len(grupo_der)

            print(f"Distancia izquierda ≈ {dist_izq:.1f} cm")
            print(f"Distancia derecha ≈ {dist_der:.1f} cm")

            # --- NUEVA CONDICIÓN: ENCERRADO POR AMBOS LADOS ---
            if dist_izq <= 25 and dist_der <= 25:
                print("\n Obstáculos a ambos lados: salida del bucle.")
                await robot.set_lights_rgb(0, 255, 0)  # Verde
                await robot.play_note(Note.A4, 0.8)
                contiuar = False
                break


            await robot.set_lights_rgb(0, 0, 255)
            await robot.play_note(Note.C5, 0.3)

            if dist_izq > dist_der:
                await robot.turn_left(90)
                print("Girando IZQUIERDA")
            else:
                await robot.turn_right(90)
                print("Girando DERECHA")

            await robot.set_wheel_speeds(5, 5)

        await asyncio.sleep(0.1)

    print("\n🔚 Fin del recorrido")
    print(f"Distancia total recorrida: {distancia_total:.2f} cm")

robot.play()