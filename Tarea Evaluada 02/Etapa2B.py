import asyncio
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth("C3_UIEC_Grupo2"))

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

    # d) Movimiento recto a 5 cm/s
    await robot.set_wheel_speeds(5, 5)

    etapa = 1  # empezamos en Etapa 1

    while True:
        prox = (await robot.get_ir_proximity()).sensors

        # Calcular distancia con tu fórmula
        dist_central = 632.19 / prox[3] + 5.97 if prox[3] > 0 else 999

        if dist_central <= 15:
            await robot.set_wheel_speeds(0, 0)  # detener

            # Señal ROJA + sonido (obstáculo detectado)
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.5)

            if etapa == 1:
                # Fin de Etapa 1 (sin luz verde aquí)
                pose_final = await robot.get_position()
                print(f"Etapa 1 completada. Posición: x={pose_final.x:.2f}, y={pose_final.y:.2f}, θ={pose_final.heading:.2f}")

                # -------- Etapa 2: inspección lateral --------
                await robot.set_lights_rgb(255, 255, 0)  # Amarillo inspección
                await robot.play_note(Note.C5, 0.3)

                # Distancias izquierda y derecha
                dist_izq = 632.19 / prox[1] + 5.97 if prox[1] > 0 else 999
                dist_der = 632.19 / prox[5] + 5.97 if prox[5] > 0 else 999

                print(f"Distancia izquierda ≈ {dist_izq:.1f} cm")
                print(f"Distancia derecha ≈ {dist_der:.1f} cm")

                if dist_izq > dist_der:
                    await robot.turn_left(90)
                    print("Girando IZQUIERDA")
                else:
                    await robot.turn_right(90)
                    print("Girando DERECHA")

                # Volver a luz AZUL tras decidir giro
                await robot.set_lights_rgb(0, 0, 255)
                await robot.play_note(Note.C4, 0.3)

                # Reanudar movimiento
                await robot.set_wheel_speeds(5, 5)
                etapa = 2  # pasamos a Etapa 2

            elif etapa == 2:
                # Fin de Etapa 2 (ahora sí luz verde final)
                await robot.set_lights_rgb(0, 255, 0)
                await robot.play_note(Note.G4, 0.5)

                pose_fin = await robot.get_position()
                print(f"Etapa 2 completada. Posición: x={pose_fin.x:.2f}, y={pose_fin.y:.2f}, θ={pose_fin.heading:.2f}")
                break  # salimos del bucle porque ya acabó la etapa 2

        await asyncio.sleep(0.1)

robot.play()
