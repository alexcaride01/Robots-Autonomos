import asyncio
import math
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth("C3_UIEC_Grupo2"))

async def get_position_mem(robot):
    pos = await robot.get_position()
    # Creamos una nueva clase Position para copiar los valores actuales
    return type('Position', (), {'x': pos.x, 'y': pos.y, 'heading': pos.heading}) # Devuelve una clase Position

def distancia_sensor(valor):
    return 632.19 / valor + 5.97 if valor > 0 else 999

@event(robot.when_play)
async def main(robot):
    # a) Reset de navegación
    await robot.reset_navigation()

    # b) Señal luminosa AZUL y señal sonora (inicio)
    await robot.set_lights_rgb(0, 0, 255)  # Azul
    await robot.play_note(Note.C4, 0.5)

    # c) Mostrar posición inicial
    pose = await robot.get_position()
    print(f"Posición inicial: x={pose.x:.2f}, y={pose.y:.2f}, θ={pose.heading:.2f}")

    # Guardamos posición inicial usando get_position_mem()
    posicion_anterior = await get_position_mem(robot)
    distancia_total = 0.0  # acumulador de distancia

    # d) Movimiento recto a 5 cm/s
    await robot.set_wheel_speeds(5, 5)

    contiuar = True
    bucle = 0

    while contiuar:
        prox = (await robot.get_ir_proximity()).sensors

        # Calcular distancia con tu fórmula
        dist_central = 632.19 / prox[3] + 5.97

        if dist_central <= 15:
            await robot.set_wheel_speeds(0, 0)  # detener

            print(f"\nDistancia central: {dist_central:.2f}")

            # Señal ROJA + sonido (obstáculo detectado)
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.5)

            # Calcular distancia recorrida desde la última posición
            posicion_actual = await get_position_mem(robot)
            dx = posicion_actual.x - posicion_anterior.x
            dy = posicion_actual.y - posicion_anterior.y
            distancia_segmento = math.sqrt(dx*2 + dy*2)
            distancia_total += distancia_segmento

            print(f"\nSegmento recorrido: {distancia_segmento:.2f} cm")
            print(f"Distancia total acumulada: {distancia_total:.2f} cm")

            # Actualizar posición anterior
            posicion_anterior = posicion_actual

            bucle += 1

            if bucle < 3:
                # Señal Amarilla inspección
                await robot.set_lights_rgb(255, 255, 0)
                await robot.play_note(Note.C5, 0.3)
                await robot.wait(1)

                # Agrupamos sensores
                grupo_izq = [prox[0], prox[1], prox[2]]
                grupo_der = [prox[4], prox[5], prox[6]]

                # Calculamos distancia promedio de cada lado
                dist_izq = sum(distancia_sensor(v) for v in grupo_izq) / len(grupo_izq)
                dist_der = sum(distancia_sensor(v) for v in grupo_der) / len(grupo_der)

                print(f"Distancia izquierda ≈ {dist_izq:.1f} cm")
                print(f"Distancia derecha ≈ {dist_der:.1f} cm")

                # Señal azul para indicar que se acabó la inspección
                await robot.set_lights_rgb(0, 0, 255)
                await robot.play_note(Note.C5, 0.3)

                if dist_izq > dist_der:
                    await robot.turn_left(90)
                    print("Girando IZQUIERDA")
                else:
                    await robot.turn_right(90)
                    print("Girando DERECHA")

                # Reanudar movimiento
                await robot.set_wheel_speeds(5, 5)

            else:
                await robot.set_lights_rgb(0, 255, 0)
                await robot.play_note(Note.C5, 0.3)
                contiuar = False

        await asyncio.sleep(0.1)

    # ==============================
    # FINAL: cálculo de la distancia total
    # ==============================
    #posicion_final = await get_position_mem(robot)
    #dx = posicion_final.x - posicion_anterior.x
    #dy = posicion_final.y - posicion_anterior.y
    #distancia_segmento = math.sqrt(dx*2 + dy*2)
    #distancia_total += distancia_segmento

    #print(f"\nSegmento final: {distancia_segmento:.2f} cm")
    #print(f"Distancia total recorrida: {distancia_total:.2f} cm")

robot.play()