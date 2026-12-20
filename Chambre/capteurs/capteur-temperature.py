# Simule la température d’une pièce et envoie les mesures via MQTT.
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

# Deux topics pour la disponibilité du capteur et les mesures.
TOPIC_STATUT = "maison/chambre/temperature/statut"
TOPIC_MESURE = "maison/chambre/temperature/mesure"

# Signale que le capteur est en ligne à chaque connexion réussie.
def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.publish(TOPIC_STATUT, "online", qos=1, retain=True)

#Create an MQTT client
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect

#Last Will En cas de coupure, le broker publie le statut offline.
client.will_set(TOPIC_STATUT, "offline", qos=1, retain=True)

# Connexion au broker avec les identifiants du projet et le certificat TLS.
client.username_pw_set(os.environ["MQTT_USERNAME"], os.environ["MQTT_PASSWORD"])
client.tls_set(ca_certs="/app/ca.crt")
client.connect("broker", 8883, 60)
# La connexion MQTT reste active pendant la simulation.
client.loop_start()


temperature = round(random.uniform(18, 32), 1)

while True:
    # La température varie légèrement et reste entre 18 et 32 °C.
    temperature = round(min(32, max(18, temperature + random.uniform(-0.3, 0.3))), 1)

    # La mesure contient l’identifiant du capteur, l’heure UTC, la valeur et l’unité.
    mesure = {
        "id": "temperature_chambre",
        "horodatage": datetime.now(timezone.utc).isoformat(),
        "valeur": temperature,
        "unite": "°C"
    }

    message = json.dumps(mesure, ensure_ascii=False)
    client.publish(TOPIC_MESURE, message)
    print("Mesure publiée :", message)

    # Une mesure toutes les 60 secondes.
    time.sleep(60)