# Simule un détecteur de mouvement dans une pièce.
import json
import random
import os
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
#topic
TOPIC_STATUT = "maison/chambre/mouvement/statut"


# Signale que le détecteur est en ligne à chaque connexion réussie.
def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.publish(TOPIC_STATUT, "online", qos=1, retain=True)


client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
# En cas de coupure, le broker publie le statut offline.
client.will_set(TOPIC_STATUT, "offline", qos=1, retain=True)
# Connexion au broker avec les identifiants du projet et le certificat TLS.
client.username_pw_set(os.environ["MQTT_USERNAME"], os.environ["MQTT_PASSWORD"])
client.tls_set(ca_certs="/app/ca.crt")
client.connect("broker", 8883, 60)
client.loop_start()

while True:
    # ON indique un mouvement. OFF indique son absence.
    mouvement = random.choice(["ON", "OFF"])

    # Ajoute l’identifiant du détecteur et l’heure UTC à la lecture.
    message = {
        "id": "mouvement_chambre",
        "horodatage": datetime.now(timezone.utc).isoformat(),
        "valeur": mouvement,
    }

    client.publish("maison/chambre/mouvement/etat", json.dumps(message))
    # Le délai avant la prochaine lecture est de 30 ou 60 secondes.
    time.sleep(random.choice([30, 60]))