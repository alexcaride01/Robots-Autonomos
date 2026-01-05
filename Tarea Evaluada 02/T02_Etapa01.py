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

    continuar = True

    # e) Detección de obstáculo a 15 cm
    while continuar:
        prox = (await robot.get_ir_proximity()).sensors

        if 632.19 / prox[3] + 5.97 <= 15:  # calibrar este umbral para ~15 cm
            await robot.set_wheel_speeds(0, 0)  # detener

            # f) Señal ROJA + sonido (obstáculo detectado)
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.5)

            # g) Señal VERDE + sonido (fin de etapa)
            await robot.set_lights_rgb(0, 255, 0)
            await robot.play_note(Note.G4, 0.5)

            # i) Mostrar nueva posición y distancia recorrida
            pose_final = await robot.get_position()
            print(f"Posición final: x={pose_final.x:.2f}, y={pose_final.y:.2f}, θ={pose_final.heading:.2f}")
            print(f"Distancia recorrida: {pose_final.x - pose.x:.2f} cm (aprox)")

            continuar = False

        await asyncio.sleep(0.1)


robot.play()