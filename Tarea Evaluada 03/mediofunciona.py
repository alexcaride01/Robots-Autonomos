# T03_E03.py — Etapa 3
# Arranca como Etapa 2 (seguir JSON). Si la realidad no coincide o hay obstáculo frontal,
# hace inspección como Etapa 1 (detenerse, inspección izq/der, decidir 90º por mayor espacio).
# Crea T03_Entorno_actualizado.json: solo actualiza puntos donde hubo inspección/cambio.

import asyncio
import math
import json
import copy
from irobot_edu_sdk.backend.bluetooth import Bluetooth
from irobot_edu_sdk.robots import Create3, event
from irobot_edu_sdk.music import Note

robot = Create3(Bluetooth("C3_UIEC_Grupo2"))

# ---------------- Utilidades mínimas (manteniendo estructura) ----------------

async def get_position_mem(robot):
    pos = await robot.get_position()
    return type('Position', (), {'x': pos.x, 'y': pos.y, 'heading': pos.heading})

def cargar_mapa_entorno(archivo="T03_Entorno.json"):
    try:
        with open(archivo, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"  Archivo {archivo} no encontrado.")
        return []

def guardar_mapa_entorno(data, archivo="T03_Entorno_actualizado.json"):
    with open(archivo, "w") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def calcular_giro_optimo(lugar_actual):
    # Igual que en Etapa 2: decide con la info del JSON
    hay_obst_izq = lugar_actual.get("hay_obstaculo_izq", False)
    hay_obst_der = lugar_actual.get("hay_obstaculo_der", False)
    dist_izq = lugar_actual.get("obstaculo_izq", 999)
    dist_der = lugar_actual.get("obstaculo_der", 999)

    if hay_obst_izq and hay_obst_der:
        return None
    if not hay_obst_izq and hay_obst_der:
        return 'izquierda'
    if hay_obst_der and not hay_obst_izq:
        return 'izquierda'
    if not hay_obst_der and hay_obst_izq:
        return 'derecha'
    return 'izquierda' if dist_izq > dist_der else 'derecha'

async def navegar_a_punto(robot, x_objetivo, y_objetivo):
    # Mantiene la navegación directa de la Etapa 2
    pos_actual = await robot.get_position()
    dx = x_objetivo - pos_actual.x
    dy = y_objetivo - pos_actual.y
    distancia = math.sqrt(dx ** 2 + dy ** 2)
    angulo_objetivo = math.degrees(math.atan2(dy, dx))
    angulo_actual = pos_actual.heading
    dif = angulo_objetivo - angulo_actual
    while dif > 180: dif -= 360
    while dif < -180: dif += 360
    if abs(dif) > 5:
        if dif > 0:
            await robot.turn_left(abs(dif))
        else:
            await robot.turn_right(abs(dif))
    await robot.set_wheel_speeds(5, 5)
    await asyncio.sleep(distancia / 5)
    await robot.set_wheel_speeds(0, 0)

# ---------------- Lectura/inspección (Etapa 1) ----------------

def distancia_cm(val):
    # Tu fórmula: d = 632.19/val + 5.97 (protegida)
    return 632.19 / val + 5.97 if val and val > 0 else 999.0

async def medir_entorno_actual(robot):
    # Índices usados en tus etapas: izq=1, frente=3, der=5
    sensors = (await robot.get_ir_proximity()).sensors
    v_izq = sensors[1].value if len(sensors) > 1 else 0
    v_fro = sensors[3].value if len(sensors) > 3 else 0
    v_der = sensors[5].value if len(sensors) > 5 else 0

    d_izq = round(distancia_cm(v_izq), 3)
    d_fro = round(distancia_cm(v_fro), 3)
    d_der = round(distancia_cm(v_der), 3)

    return {
        "obstaculo_izq": d_izq,
        "obstaculo_der": d_der,
        "obstaculo_frente": d_fro,
        "hay_obstaculo_izq": d_izq <= 15,
        "hay_obstaculo_der": d_der <= 15
    }

def difiere(previo: dict, medido: dict):
    # Cualquier diferencia estricta en distancias/flags cuenta como inconsistencia
    claves = ["obstaculo_izq", "obstaculo_der", "obstaculo_frente",
              "hay_obstaculo_izq", "hay_obstaculo_der"]
    for k in claves:
        if k not in previo or previo[k] != medido[k]:
            return True
    return False

# ---------------- Programa principal ----------------

@event(robot.when_play)
async def main(robot):
    mapa_entorno = cargar_mapa_entorno("T03_Entorno.json")
    if not mapa_entorno:
        print("No se pudo cargar el mapa del entorno.")
        return

    # Copia: solo se actualizarán puntos con inspección/cambio
    mapa_actualizado = copy.deepcopy(mapa_entorno)

    await robot.reset_navigation()
    await robot.set_lights_rgb(0, 0, 255)
    await robot.play_note(Note.G4, 0.5)

    pose = await robot.get_position()
    print(f"Posición inicial: x={pose.x:.2f}, y={pose.y:.2f}, θ={pose.heading:.2f}")

    distancia_total = 0.0
    pos_anterior = await get_position_mem(robot)

    for i, lugar in enumerate(mapa_entorno):
        print(f"\nPunto {i + 1}/{len(mapa_entorno)} — destino ({lugar['x']:.1f}, {lugar['y']:.1f})")

        # 1) Seguir el plan del JSON (Etapa 2)
        await robot.set_lights_rgb(0, 0, 255)
        await navegar_a_punto(robot, lugar["x"], lugar["y"])
        await robot.set_lights_rgb(255, 0, 0)
        await robot.wait(0.5)

        # Distancia recorrida (sin tocar estructura)
        pos_actual = await get_position_mem(robot)
        dx = pos_actual.x - pos_anterior.x
        dy = pos_actual.y - pos_anterior.y
        distancia_segmento = math.sqrt(dx ** 2 + dy ** 2)
        distancia_total += distancia_segmento
        print(f"  Posición: ({pos_actual.x:.2f}, {pos_actual.y:.2f})")
        print(f"  Segmento: {distancia_segmento:.2f} cm  —  Total: {distancia_total:.2f} cm")

        # 2) Al llegar: medir realidad y comparar con JSON
        medido = await medir_entorno_actual(robot)
        inconsistente = difiere(lugar, medido) or (medido["obstaculo_frente"] <= 15)

        if inconsistente:
            # --- Etapa 1: inspección y decisión por mayor espacio ---
            await robot.set_wheel_speeds(0, 0)
            await robot.set_lights_rgb(255, 0, 0)
            await robot.play_note(Note.E4, 0.4)

            # Breve inspección (amarillo)
            await robot.set_lights_rgb(255, 255, 0)
            await robot.play_note(Note.C5, 0.3)

            # Decisión de giro por medición real
            dist_izq = medido["obstaculo_izq"]
            dist_der = medido["obstaculo_der"]
            if dist_izq <= 15 and dist_der <= 15:
                print("  Bloqueado por ambos lados tras inspección. Fin.")
                await robot.set_lights_rgb(255, 0, 0)
                await robot.play_note(Note.C4, 0.8)
                # Actualiza copia del punto (marcando actualizado) y termina
                entrada = mapa_actualizado[i]
                for k, v in medido.items(): entrada[k] = v
                entrada["actualizado"] = True
                break

            # Vuelve a AZUL y ejecuta giro según mayor espacio real
            await robot.set_lights_rgb(0, 0, 255)
            await robot.play_note(Note.C4, 0.3)
            if dist_izq > dist_der:
                print(f"  Inconsistencia detectada → giro IZQUIERDA (espacio {dist_izq:.1f} cm)")
                await robot.turn_left(90)
            else:
                print(f"  Inconsistencia detectada → giro DERECHA (espacio {dist_der:.1f} cm)")
                await robot.turn_right(90)

            # Guardar actualización SOLO de este punto en el nuevo JSON (manteniendo estructura)
            entrada = mapa_actualizado[i]
            for k, v in medido.items(): entrada[k] = v
            entrada["actualizado"] = True
        else:
            # 3) Si no hay inconsistencia: seguir como Etapa 2 (sin tocar entrada)
            direccion = calcular_giro_optimo(lugar)
            await robot.set_lights_rgb(0, 0, 255)
            await robot.play_note(Note.E4, 0.25)

            if direccion is None:
                print("  Sin salida según mapa. Fin del recorrido.")
                await robot.set_lights_rgb(255, 0, 0)
                await robot.play_note(Note.C4, 0.8)
                break
            if direccion == 'izquierda':
                print(f"  Girando IZQUIERDA (mapa: {lugar['obstaculo_izq']:.1f} cm)")
                await robot.turn_left(90)
            else:
                print(f"  Girando DERECHA (mapa: {lugar['obstaculo_der']:.1f} cm)")
                await robot.turn_right(90)

        pos_anterior = pos_actual
        await asyncio.sleep(0.2)

    # Fin y guardado del nuevo JSON
    await robot.set_lights_rgb(0, 255, 0)
    await robot.play_note(Note.A4, 1.0)

    guardar_mapa_entorno(mapa_actualizado, "T03_Entorno_actualizado.json")

    print("\n" + "=" * 50)
    print("ETAPA 3 COMPLETADA (con inspección si hubo inconsistencias)")
    print("=" * 50)
    print(f"Distancia total: {distancia_total:.2f} cm")
    print(f"Puntos visitados: {len(mapa_entorno)}")
    print("Se generó: T03_Entorno_actualizado.json (solo entradas modificadas llevan 'actualizado': true)")
