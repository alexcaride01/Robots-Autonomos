from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import event, Robot, Create3
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth(name="C3_UIEC_Grupo2"))

def print_pos(robot, label=""):
    print(label, "(x, y, heading) =", robot.pose)

@event(robot.when_play)
async def play(robot):

    # Configurar velocidad de movimiento (1.0 cm/s en ambas ruedas)
    #await robot.set_wheel_speeds(1.0, 1.0)

    # Luz roja + sonido
    await robot.set_lights_on_rgb(255, 0, 0)      # Rojo
    await robot.play_note(Note.B4, 0.5)

    # Posición inicial (estación de carga)
    print_pos(robot, "Estación de Carga:")

    # Retroceder 20 cm
    await robot.move(-20)

    # Posición tras retroceso (Punto Inicio Misión)
    print_pos(robot, "Punto Inicio Misión:")

    # Esperar 1 segundo
    await robot.wait(1)

    # Luz azul de Parte A
    await robot.set_lights_on_rgb(0, 0, 255)  # Azul
    await robot.play_note(Note.B5, 0.5)

    # Giro de 180ª
    await robot.turn_left(180)

    # Avance de 60 cm
    await robot.move(60)

    await robot.turn_left(90) # Decisión de Pablo (Giro de 90º a la izquierda)

    # Esperar a 1
    await robot.wait(1)

    # Luz azul Parte B
    await robot.set_lights_on_rgb(0, 0, 255)  # Azul
    await robot.play_note(Note.B5, 0.5)

    await robot.move(250)

    await robot.turn_left(180)

    await robot.wait(1)

    # Luz azul parte C
    await robot.set_lights_on_rgb(0, 0, 255)  # Azul
    await robot.play_note(Note.B4, 0.5)

    await robot.move(250)

    await robot.turn_right(90)

    await robot.move(60)

    # Posición final de la misión
    print_pos(robot, "Punto Final Misión:")

    await robot.wait(1)

    # Luz final + sonido
    await robot.set_lights_on_rgb(0, 255, 0)  # Verde
    await robot.play_note(Note.B4, 0.5)

robot.play()