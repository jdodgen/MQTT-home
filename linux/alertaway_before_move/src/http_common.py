# MIT licence copyright 2026 jim dodgen
# common thing used by the alertaway tools
#
VERSION = "2.1"
import os
import uuid
import socket
import sqlite3
import asyncio
import aiosqlite
import json
from contextlib import asynccontextmanager, contextmanager
import ipaddress
import re


# production ports
# DB_NAME = "devices.db"

VOICE_PORT = 8088
EMAIL_PORT = 8087
CONFIG_PORT = 8086
CAM_PORT = 8085
EVENTS_PORT = 8084
TRIGGERS_PORT = 8083
TIMERS_PORT = 8082
HTTP_MAIN_PORT = 8081
if hasattr(os, 'getuid'):
    if os.getuid() == 0:
        HTTP_MAIN_PORT = 80

Z2M_PORT = 8080 # default
#
# testing ports
#
# Z2M_PORT = 8080
# EMAIL_PORT = 8080
# CONFIG_PORT = 8080
# CAM_PORT = 8080
# EVENTS_PORT = 8080
# TRIGGERS_PORT = 8080
# TIMERS_PORT = 8080
# HTTP_MAIN_PORT = 8080

DB_NAME = "devices.db"
DB_TIMEOUT = 120 
BASE_FAXMO_PORT = 56000

PCN_INTERVAL = 30
ZIGBEE_REFRESH_SECONDS = 30
ZIGBEE2MQTT_BRIDGE_DEVICES = "zigbee2mqtt/bridge/devices"
ZIGBEE2MQTT_BRIDGE_REQUEST_DEVICES = "zigbee2mqtt/bridge/request/devices"
#
MQTT_SERVICE_Q_TIMEOUT = 60*60*4   # seconds every four hours if it times out then zb/ip devices are refreshed and "home/MQTT_devices" is published
MQTT_KEEPALIVE = 120
MQTT_LOCAL_IP = "localhost"
MQTT_LOCAL_PORT = "1883"
MQTT_LOCAL_SSL = False
MQTT_LOCAL_USER = ""
MQTT_LOCAL_PASSWORD = ""
MOSQUITTO_CONF_PATH = "/etc/mosquitto/mosquitto.conf"
MOSQUITTO_SLEEP_SECONDS = 1000 # change when checking for termination in future versions
#
HOME_MQTT_DEVICES = "home/MQTTdevices/configuration"  # Normalized json of ALL devices.  home-broker "publish reatain"s this for other apps it has all the zb and ip devices unified
#WATCH_DOG_QUEUE_TIMEOUT = 20
WATCHDOG_TIMER = 10
FAUXMO_DEFAULT_DIR = "." #"/etc/fauxmo"  
FAUXMO_CONFIG_FILE_PATH = FAUXMO_DEFAULT_DIR+"/config.json"

MQTTPLUGIN = "mqttplugin.py"
FAUXMO_SLEEP_SECONDS = 240 # wake up every 4 minutes, Zzzzzz

HTTP_IMAGE_TIMEOUT = 10

VERSON = "2.0"

def ports():
    return {
    "config_port":  CONFIG_PORT, 
    "events_port":  EVENTS_PORT,
    "cam_port":     CAM_PORT,
    "email_port":   EMAIL_PORT,
    "triggers_port": TRIGGERS_PORT,
    "timers_port": TIMERS_PORT,
    "http_main_port": HTTP_MAIN_PORT,
    }
    
async def get_config_async():
    # 'async with' handles opening and automatically closing the connection
    async with db_connect() as db:
        # 'execute' is an async method; use 'async with' to handle the cursor
        async with db.execute("SELECT * FROM config WHERE id = 0") as cursor:
            # 'fetchone' is also a coroutine and must be awaited
            row = dict(await cursor.fetchone())
    raw_forwards = row.get("cloud_broker_forwards") or "[]"
    try:
        forwards_list = json.loads(raw_forwards)
        row["cloud_broker_forwards"] = "\n".join(forwards_list) if isinstance(forwards_list, list) else ""
    except (json.JSONDecodeError, TypeError):
        row["cloud_broker_forwards"] = ""
    raw_subscribes = row.get("cloud_broker_subscribes") or "[]"
    try:
        subscribes_list = json.loads(raw_subscribes)
        row["cloud_broker_subscribes"] = "\n".join(subscribes_list) if isinstance(subscribes_list, list) else ""
    except (json.JSONDecodeError, TypeError):
        row["cloud_broker_subscribes"] = ""
    return row



def get_db_config():
    """Retrieves all configuration fields as a dictionary."""
    try:
        with db_connect_sync() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM config WHERE id = 0")
            row = dict(cursor.fetchone())
            # Convert the Row object into a standard dictionary
            raw_forwards = row.get("cloud_broker_forwards") or "[]"
            try:
                forwards_list = json.loads(raw_forwards)
                row["cloud_broker_forwards"] = "\n".join(forwards_list) if isinstance(forwards_list, list) else ""
            except (json.JSONDecodeError, TypeError):
                row["cloud_broker_forwards"] = ""
            raw_subscribes = row.get("cloud_broker_subscribes") or "[]"
            try:
                subscribes_list = json.loads(raw_subscribes)
                row["cloud_broker_subscribes"] = "\n".join(subscribes_list) if isinstance(subscribes_list, list) else ""
            except (json.JSONDecodeError, TypeError):
                row["cloud_broker_subscribes"] = ""
            return dict(row) if row else None
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
        
def is_valid_mqtt_topic(topic: str) -> bool:
  if not topic or " " in topic or "\x00" in topic:
    return False
  levels = topic.split("/")
  for i, level in enumerate(levels):
    # '+' must be the only character in its level
    if "+" in level and level != "+":
      return False
    # '#' must be the only character in its level AND the very last level
    if "#" in level and (level != "#" or i != len(levels) - 1):
      return False
  return True
  


import ipaddress
import re

# Requires either a single-label hostname (e.g., localhost)
# OR a multi-label domain where the final TLD is not all digits
HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$"
)
ALL_NUMERIC_TLD_RE = re.compile(r"\.[0-9]+$")


def valid_host_syntax(host: str) -> bool:
  if not host or not isinstance(host, str):
    return False
  host = host.strip()
  try:
    ipaddress.ip_address(host)
    return True
  except ValueError:
    pass
  if all(part.isdigit() for part in host.split(".")):
    return False
  if ALL_NUMERIC_TLD_RE.search(host):
    return False
  return bool(HOSTNAME_RE.match(host))

def is_valid_port(port: str | int) -> bool:
  if port is None or isinstance(port, bool):
    return False
  try:
    port_num = int(str(port).strip())
    return 1 <= port_num <= 65535
  except ValueError:
    return False


def nav_section(raw=False):
    my_ip = get_ip()
    raw_nav = f'''
    <h1>AlertAway Toolbox</h1>
    <nav>
        <a href="http://{ my_ip }:{ HTTP_MAIN_PORT }">MQTT/IP Devices</a>
        <a href="http://{ my_ip }:{ HTTP_MAIN_PORT }/zigbee2mqtt">zigbee2mqtt</a>
        <a href="http://{ my_ip }:{ VOICE_PORT }">Voice</a>
        <a href="http://{ my_ip }:{ TRIGGERS_PORT }">Triggers</a>
        <a href="http://{ my_ip }:{ TIMERS_PORT }">Timers</a>
        <a href="http://{ my_ip }:{ EVENTS_PORT }">Email Events</a>
        <a href="http://{ my_ip }:{ EMAIL_PORT }">Email Addrs</a>
        <a href="http://{ my_ip }:{ CAM_PORT }">Cameras</a>
        <a href="http://{ my_ip }:{ CONFIG_PORT }">Configuration</a>
    </nav>
    '''
    if raw: 
        return raw_nav;
    return {"nav_section": raw_nav}
 
def get_ip():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip
    
#def get_broker_port():
#    cfg = get_db_config()
#    return cfg["broker_mqtt_port"]

@contextmanager
def db_connect_sync(row_factory=True):
    import database
    db = sqlite3.connect(DB_NAME)
    try:
        if row_factory:
            db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON;")
        try:  # see if db exists
            db.execute("SELECT rowid FROM config WHERE id = 0")
        except sqlite3.OperationalError:
            database.initialize(db)
        yield db
        db.commit()          # Auto-commits if the 'with' block finishes without error
    except Exception:
        db.rollback()        # Rolls back cleanly if an exception happens inside 'with'
        raise
    finally:
        db.close()

@asynccontextmanager
async def db_connect():
    import database
    db = await aiosqlite.connect(DB_NAME)
    try:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON;")
        try:  # see if db exists
            await db.execute("SELECT rowid FROM config WHERE id = 0")
        except Exception:
            await database.aio_initialize(db)
        yield db
        await db.commit()    # Auto-commits if the 'async with' block finishes without error
    except Exception:
        await db.rollback()
        raise
    finally:
        await db.close()

    
def get_uuid():
    # Get the hardware address
    mac_int = uuid.getnode()
    # Convert to uppercase hex and ensure it's padded correctly
    # This gives you something like 'AABBCCDDEEFF'
    uid = f"{mac_int:012X}"
    return uid

def patch_db():
    """Retrieves all configuration fields as a dictionary."""
    try:
        with db_connect_sync() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("alter table config add cloud_broker_forwards TEXT DEFAULT '[\"home/+/+/power\"]' CHECK (json_valid(cloud_broker_forwards))")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            pass  # Column already exists; safe to ignore
        elif "no such table" in str(e).lower():
            pass  # new db so patch not needed
        else:
            print(f"Database error: {e}")
    try:
        with db_connect_sync() as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("alter table config add cloud_broker_subscribes TEXT DEFAULT '[]' CHECK (json_valid(cloud_broker_forwards))")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e).lower():
            pass  # Column already exists; safe to ignore
        elif "no such table" in str(e).lower():
            pass  # new db so patch not needed
        else:
            print(f"Database error: {e}")
        
patch_db()  

if __name__ == "__main__":
    print(valid_host_syntax("1.1.1.9999999"))
    # with db_connect_sync() as db:
        # cursor = db.execute("SELECT * FROM events")
        # rows = cursor.fetchall()
        # events_list = [dict(row) for row in rows]
        # print(events_list)
        
    # print("get_ip: ", get_ip())  
    # print("get_uuid: ", get_uuid())  
    # print("\n\nnav_section:", nav_section())
    # try:
        # cfg=get_db_config()
    # except Exception as e:
        # print("No database",e)
    # else:
        # print("\n\nget_db_config:",cfg)
        # print("\n\nmosquitto_configuration:",mosquitto_configuration())
        # #print("broker_port", get_broker_port())
    
    
        
