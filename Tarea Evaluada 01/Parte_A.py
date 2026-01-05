from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import event, Robot, Create3
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth(name="C3_UIEC_Grupo2"))

def print_pos(robot, label=""):
    print(label, "(x, y, heading) =", robot.pose)

@event(robot.when_play)
async def play(robot):
    # Configurar velocidad de movimiento (1.0 cm/s en ambas ruedas)
    await robot.set_wheel_speeds(1.0, 1.0)

    # Luz roja + sonido = inicio desconexión
    await robot.set_lights_on_rgb(255, 0, 0)      # Rojo
    await robot.play_note(Note.A7_SHARP, 0.5)

    # Posición inicial (estación de carga)
    print_pos(robot, "Estación de Carga:")

    # Retroceder 20 cm
    await robot.move(-20)

    # Posición tras retroceso (Punto Inicio Misión)
    print_pos(robot, "Punto Inicio Misión:")

    # Esperar 1 segundo
    await robot.wait(1)

    # Luz verde + sonido = fin Etapa 01
    await robot.set_lights_on_rgb(0, 255, 0)      # Verde
    await robot.play_note(Note.A7_SHARP, 0.5)

    await robot.set_lights_on_rgb(0, 0, 255)  # Azul
    await robot.play_note(Note.B5, 0.5)

    await robot.turn_left(180)

    await robot.move(60)

    await robot.turn_left(90)

    await robot.wait(1)

    await robot.set_lights_on_rgb(0, 255, 0)  # Verde
    await robot.play_note(Note.B4, 0.5)


robot.play()