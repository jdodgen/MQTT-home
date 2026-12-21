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
#import database

restart_needed = False

msg = []
# async def get_config(db_path):
    # # 'async with' handles opening and automatically closing the connection
    # async with aiosqlite.connect(db_path) as db:
        # # Set the row_factory to return Row objects (for column-name access)
        # db.row_factory = aiosqlite.Row
        # # 'execute' is an async method; use 'async with' to handle the cursor
        # async with db.execute("SELECT * FROM config WHERE id = 0") as cursor:
            # # 'fetchone' is also a coroutine and must be awaited
            # row = dict(await cursor.fetchone())
    # raw_forwards = row.get("cloud_broker_forwards") or "[]"
    # try:
        # forwards_list = json.loads(raw_forwards)
        # row["cloud_broker_forwards"] = "\n".join(forwards_list) if isinstance(forwards_list, list) else ""
    # except (json.JSONDecodeError, TypeError):
        # row["cloud_broker_forwards"] = ""
    # return row

async def update_config(db_path, data):
    global restart_needed
    restart_needed = True
    if data['cloud_broker_ip'].strip():
        if config.valid_host_syntax(data['cloud_broker_ip']):
            if data['cloud_broker_port'].strip() and config.is_valid_port(data['cloud_broker_port']):
                pass
            else:
                return f"Invalid port '{data['cloud_broker_port']}'"
        else:
            return f"invalid host syntax '{data['cloud_broker_ip']}'"
    forward_text = data.get("cloud_broker_forwards", "")
    forward_topics = []
    for line in forward_text.splitlines():
        cleaned = line.strip()
        if cleaned:
            if config.is_valid_mqtt_topic(cleaned):
                forward_topics.append(cleaned)
            else:
                return f"Not a valid MQTT topic '{cleaned}'"
    forward_json = json.dumps(forward_topics)
    subscribe_text = data.get("cloud_broker_subscribes", "")
    subscribe_topics = []
    for line in subscribe_text.splitlines():
        cleaned = line.strip()
        if cleaned:
            if config.is_valid_mqtt_topic(cleaned):
                subscribe_topics.append(cleaned)
            else:
                return f"Not a valid MQTT topic '{cleaned}'"
    subscribe_json = json.dumps(subscribe_topics)
    # 'async with' ensures the connection is closed even if an error occurs
    # print(f"update_config: {data}")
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
                    cloud_broker_mqtt_keepalive = ?,
                    cloud_broker_forwards = ?,
                    cloud_broker_subscribes = ?,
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
                                data['cloud_broker_mqtt_keepalive'],
                                #data['cloud_broker_forwards'],
                                forward_json,
                                subscribe_json,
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
    config_row = await config.get_config_async()  #(request.app['db_path'])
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
        await reconfigure_reload_mosquitto()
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

#
def main():    
    web.run_app(init_app(), port=config.CONFIG_PORT)
        

# def start_daemon():
    # p = multiprocessing.Process(target=main)
    # p.start()
    # return p

if __name__ == "__main__":
    main()
