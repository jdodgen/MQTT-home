import asyncio
import http_common as config
import restart_service
import json
import os
import re
import tempfile
import textwrap
import restart_service


def config_text():
    port = config.MQTT_LOCAL_PORT.strip()
    if port and config.is_valid_port(port):
        pass
    else:
        port = "1883"
    mosquitto_config = \
        textwrap.dedent(f'''
        # mosquitto config file
        # created by reload_mosquitto_config.py so make changes there
        # using items from the config table
        #
        # --- Local Broker Settings ---
        listener {port} 0.0.0.0
        allow_anonymous true

        persistence true
        persistence_location /var/lib/mosquitto/
        log_dest file /var/log/mosquitto/mosquitto.log
        ''')
    row = config.get_db_config()
    forward_topics = []
    for t in (row.get("cloud_broker_forwards") or "").splitlines():
        cleaned = t.strip()
        if config.is_valid_mqtt_topic(cleaned):
            forward_topics.append(cleaned)
        else:
            mosquitto_config += f"# invalid forward topic '{cleaned}'\n"
    subscribe_topics = []
    for t in (row.get("cloud_broker_subscribes") or "").splitlines():
        cleaned = t.strip()
        if config.is_valid_mqtt_topic(cleaned):
            subscribe_topics.append(cleaned)
        else:
            mosquitto_config += f"# invalid subscribe topic '{cleaned}'\n"
    #print(repr(row.get('cloud_broker_ip')))
    #print(f"cloud_broker_ip '{row.get('cloud_broker_ip')}'")
    if (forward_topics or subscribe_topics) and row.get("cloud_broker_ip",None) and row.get("cloud_broker_port", None):
        mosquitto_config += \
            textwrap.dedent(f'''
            # --- bridge to remote broker ---
            connection cloud-broker
            address {row.get("cloud_broker_ip").strip()}:{row.get("cloud_broker_port")}
            ''')
        if row.get("cloud_broker_ssl"):
            mosquitto_config += \
                textwrap.dedent(f'''
                # --- using ssl ---
                remote_username {row.get("cloud_broker_user").strip()}
                remote_password {row.get("cloud_broker_password").strip()}
                bridge_cafile /etc/ssl/certs/ca-certificates.crt
                bridge_tls_version tlsv1.2
                keepalive_interval  {row.get("cloud_broker_mqtt_keepalive")}
                ''')
        for topic in forward_topics:  # they are cleaned and valadated above
            mosquitto_config += f"topic {topic} out 1\n" 
        for topic in subscribe_topics:  # they are cleaned and valadated above
            mosquitto_config += f"topic {topic} in 1\n" 
    mosquitto_config += "# --- end ---"
    return mosquitto_config

def _write_atomic(config_text: str, target_path: str) -> None:
    target_dir = os.path.dirname(target_path)
    with tempfile.NamedTemporaryFile("w", dir=target_dir, delete=False) as tmp:
        tmp.write(config_text)
        tmp_path = tmp.name
    os.chmod(tmp_path, 0o640)
    os.replace(tmp_path, target_path)
    
def refresh():
    try:
        txt = config_text()
        msg = None
        try:
            _write_atomic(txt, config.MOSQUITTO_CONF_PATH)
            try:
                msg=restart_service.restart("mosquitto"),
            except:
                print("mosquitto restart failed")
        except:
            msg="config write failed"
    except:
        msg = "creating config text failed"
    return msg, txt
    

if __name__ == "__main__":
    msg, txt = refresh()
    print(msg)
    print(txt)
