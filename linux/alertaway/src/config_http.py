import asyncio
from aiohttp import web
import aiohttp_jinja2
import jinja2
import aiosqlite
import http_common as config
import restart_service
import json
import os
import re
import tempfile

restart_needed = False

msg = []
async def get_config(db_path):
    # 'async with' handles opening and automatically closing the connection
    async with aiosqlite.connect(db_path) as db:
        # Set the row_factory to return Row objects (for column-name access)
        db.row_factory = aiosqlite.Row
        # 'execute' is an async method; use 'async with' to handle the cursor
        async with db.execute("SELECT * FROM config WHERE id = 0") as cursor:
            # 'fetchone' is also a coroutine and must be awaited
            row = await cursor.fetchone()
        return row

async def update_config(db_path, data):
    global restart_needed
    restart_needed = True
    submitted_text = data.get("cloud_broker_forwards", "")
    topics = [line.strip() for line in submitted_text.splitlines() if line.strip()]
    json_to_save = json.dumps(topics)

# Pass json_to_save into your SQLite query for cloud_broker_forwards

    # 'async with' ensures the connection is closed even if an error occurs
    print(f"update_config: {data}")
    async with aiosqlite.connect(db_path) as db:
        # Business logic remains the same
        ssl_val = 1 if 'ssl' in data else 0
        
        sql = """UPDATE config SET 
                    alive_interval = ?, 
                    publish = ?,
                    -- cloud broker (optional)
                    cloud_broker_ip = ?,
                    cloud_broker_port = ?,
                    cloud_broker_ssl = ?,
                    cloud_broker_user = ?,
                    cloud_broker_password = ?,
                    cloud_broker_sleep_seconds = ?,
                    cloud_broker_mqtt_keepalive = ?,
                    cloud_broker_forwards = ?,
                    --- 
                    gmail_password = ?,
                    gmail_user = ?,
                    lat_long = ?
                 WHERE id = 0"""
        # In aiosqlite, .execute() and .commit() must be awaited
        await db.execute(sql, (
                                data['alive_interval'], 
                                data['publish'],
                                #data['zigbee_refresh_seconds'],
                                #-- cloud broker (optional)
                                data['cloud_broker_ip'],
                                data['cloud_broker_port'],
                                data.get('cloud_broker_ssl', '0'),
                                data['cloud_broker_user'],
                                data['cloud_broker_password'],
                                data['cloud_broker_sleep_seconds'],
                                data['cloud_broker_mqtt_keepalive'],
                                #data['cloud_broker_forwards'],
                                json_to_save,
                                #
                                data['gmail_password'],
                                data['gmail_user'],
                                data['lat_long'],
        ))
        await db.commit()
    return "Updated"

# --- Handlers ---
@aiohttp_jinja2.template("config.html")
async def handle_index(request):
    global msg
    config_row = dict(await get_config(request.app['db_path']))
    raw_forwards = config_row.get("cloud_broker_forwards") or "[]"
    try:
        forwards_list = json.loads(raw_forwards)
        config_row["cloud_broker_forwards"] = "\n".join(forwards_list) if isinstance(forwards_list, list) else ""
    except (json.JSONDecodeError, TypeError):
        config_row["cloud_broker_forwards"] = ""

    if restart_needed == True:
        msg.append("Do not forget to restart Daemons")

    stuff = {
        "config": config_row, 
        "nav_section": config.nav_section(raw=True), 
        "config_msg": msg
    }
    msg = []
    return stuff

    
@aiohttp_jinja2.template("config.html")
async def handle_update(request):
    global restart_needed
    global msg
    # Retrieve form data from POST
    data = await request.post()
    # print(data)
    action = data.get('action')
    if action == 'update':
        msg.append(await update_config(request.app['db_path'], data))
        print (f"update_config returned {msg}")
        restart_needed = True
    elif action == 'restart':
       msg = restart()
       print (f"restart returned {msg}")
       restart_needed = False
    elif action == "mosquitto":
        msg.append(restart_service.restart("mosquitto"))
    #if restart_needed == True:
        #msg.append("Do not forget to restart Daemons")
    return web.HTTPFound('/')
    
def restart():
    msg = [
    restart_service.restart("alertaway-timers-daemon"),
    restart_service.restart("alertaway-send_emails_daemon"),
    restart_service.restart("alertaway-fauxmo_manager"),
    restart_service.restart("alertaway-mqtt_service_task"),
    ]
    print(f"restart {msg}")
    return msg

# --- App Setup ---
async def init_app():
    app = web.Application()
    app.router.add_static('/static/', path='static', name='static') 
    app['db_path'] = config.DB_NAME
    aiohttp_jinja2.setup(app, loader=jinja2.FileSystemLoader("./templates"))
       
    app.add_routes([
        web.get('/', handle_index),
        web.post('/update', handle_update),
    ])
    return app

#### mosquitto config tool   
base_config = \
f'''
# --- Local Broker Settings ---
listener {config.MQTT_LOCAL_PORT} 0.0.0.0
allow_anonymous true

persistence true
persistence_location /var/lib/mosquitto/
log_dest file /var/log/mosquitto/mosquitto.log
'''


# --- Outbound SSL Bridge (must come last) ---
bridge_config = \
'''
connection jed-bridge
address jed.com:8883
topic home/+/foobar out 1

bridge_capath /etc/ssl/certs
bridge_tls_version tlsv1.2

# Optional authentication
# remote_username your_username
# remote_password your_password

cleansession false
remote_clientid alertaway-home-bridge
'''

CONF_PATH = "/etc/mosquitto/conf.d/cloud-bridge.conf"

# Disallow control characters, spaces, and '#' not at the end of a topic
INVALID_TOPIC_RE = re.compile(r"[\x00-\x1f\x7f\s]|#(?!$)")


def is_valid_mqtt_pattern(pattern: str) -> bool:
    if not pattern or "#" in pattern[:-1]:
        return False
    if INVALID_TOPIC_RE.search(pattern):
        return False
    # '+' must occupy an entire topic level on its own
    for level in pattern.split("/"):
        if "+" in level and level != "+":
            return False
    return True

async def get_bridge_topics(db: aiosqlite.Connection) -> list[str]:
    # Swap query if 'cloud_broker_forwards' is a row key in a settings table:
    # "SELECT value FROM settings WHERE key = 'cloud_broker_forwards'"
    async with db.execute(
        "SELECT cloud_broker_forwards FROM  config WHERE id = 1"
    ) as cursor:
        row = await cursor.fetchone()

    if not row or not row[0]:
        return []

    raw_topics = json.loads(row[0])
    return [t.strip() for t in raw_topics if isinstance(t, str) and t.strip()]


def render_bridge_config(
    address: str,
    username: str,
    password: str,
    topics: list[str],
    direction: str = "out",
    qos: int = 1,
) -> str:
    lines = [
        "# Auto-generated from cloud_broker_forwards — do not edit manually",
        "connection cloud-bridge",
        f"address {address}",
        f"remote_username {username}",
        f"remote_password {password}",
        "bridge_capath /etc/ssl/certs",
        "bridge_tls_version tlsv1.2",
        "try_private false",
        "cleansession true",
        "notifications false",
        "",
    ]

    for pattern in topics:
        if not is_valid_mqtt_pattern(pattern):
            raise ValueError(f"Invalid MQTT topic pattern: {pattern!r}")
        lines.append(f"topic {pattern} {direction} {qos}")

    return "\n".join(lines) + "\n"


def _write_atomic(config_text: str, target_path: str) -> None:
    target_dir = os.path.dirname(target_path)
    with tempfile.NamedTemporaryFile("w", dir=target_dir, delete=False) as tmp:
        tmp.write(config_text)
        tmp_path = tmp.name

    os.chmod(tmp_path, 0o640)
    os.replace(tmp_path, target_path)


async def apply_bridge_config(
    db: aiosqlite.Connection,
    address: str,
    username: str,
    password: str,
    target_path: str = CONF_PATH,
) -> None:
    topics = await get_bridge_topics(db)
    cfg = render_bridge_config(address, username, password, topics)

    # Offload synchronous file replacement to a worker thread
    await asyncio.to_thread(_write_atomic, cfg, target_path)

    # Reload Mosquitto asynchronously
    proc = await asyncio.create_subprocess_exec(
        "systemctl",
        "reload",
        "mosquitto",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to reload mosquitto: {stderr.decode().strip()}")

### mosquitto tool end

def main():    
    web.run_app(init_app(), port=config.CONFIG_PORT)
        

# def start_daemon():
    # p = multiprocessing.Process(target=main)
    # p.start()
    # return p

if __name__ == "__main__":
    main()
