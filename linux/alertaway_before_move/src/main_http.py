import os
import jinja2
import aiohttp_jinja2
from aiohttp import web
#import database
import re
import paho.mqtt.publish as publish
#import message
import mqtt_hello
import restart_service
from fauxmo_manager import build_cfg
import http_common as config
import device_sql_tools as dev


DB_NAME =   config.DB_NAME
OUR_PORT =  config.HTTP_MAIN_PORT

#MAIN_Q=None  #  messages queue

# DB=None # built per process
#msg=None   # built per process from message.message
# conditional print
import os 
my_name = "main_http"
xprint = print # copy print
def print(*args, **kwargs): # replace print
    #return
    xprint("["+my_name+"]", *args, **kwargs) # the copied real print
#

# Global placeholders from your snippet
#shared, q, btc, db_values = [], True, None, None, None
fauxmo_task = None

# 1. Helper to replace your 'render' function
async def render_response(request, error): #,  manIP_rowid=None): # update_ip=False, manIP_rowid=None):
    # global DB
    # This replaces your 'render' function and uses the Jinja2 engine
    # flush the message MAIN_Q 
#    while True:
        # try:
# #            MAIN_Q.get_nowait()
        # except queue.Empty:
            # break
    
        #"devices": DB.get_all_devices_features(),
    async with config.db_connect() as db:
        async with db.execute("""
            select
                mqtt_feature.mqtt_feature_id,
                mqtt_device.friendly_name,
                mqtt_device.description as device_description,
                strftime('%Y-%m-%d', mqtt_device.date, 'unixepoch', 'localtime') as date,
                mqtt_feature.property,
                mqtt_feature.description,
                mqtt_feature.type,
                mqtt_feature.access,
                mqtt_feature.topic,
                mqtt_feature.true_value,
                mqtt_feature.false_value
            from mqtt_device
            left join mqtt_feature on mqtt_feature.friendly_name = mqtt_device.friendly_name
            order by mqtt_feature.friendly_name, mqtt_feature.access desc
            """) as cursor:
            devices = await cursor.fetchall()
    context = {
    "error_message": error,
    #"do_update_IP": update_ip,
    #"man_ip": DB.get_manIP_device(manIP_rowid),
    "devices": devices,
    "nav_section": config.nav_section(raw=True)
    }
    return aiohttp_jinja2.render_template('main.html', request, context)

# 2. Define Route Handlers
async def render_index(request):
    print("getting main.html")
    return await render_response(request, "")
    
async def create_IP_device(request):
    error_msg=''
    if request.method == "POST":
        #global DB
        data = await request.post()
        action = data.get("action")
        name = data["IP_frendly_name"]
        desc = data["IP_description"]
        access = None #data["IP_access"]  #sub or pub
        print("create_IP_device", name, desc)
        if name and desc: # and access:
            print("insert_or_ignore_device")
            
            #DB.insert_or_ignore_device(desc, name, "manIP")
            async with config.db_connect() as db:
                    await db.execute("""
                        insert or ignore into mqtt_device
                            (description,
                            friendly_name,
                            source)
                        values (?,?,?)
                        """,
                            (desc, name, "manIP"))
            data_list = {
                "friendly_name": name, 
                "property": "manual", #data["IP_property"],
                "description": data["IP_topic_description"],
                "type": "binary",
                "access": data["IP_access"],
                "topic": data["IP_topic"],
                "true_value": data["IP_true"],
                "false_value": data["IP_false"],
                }
            print("insert_device_feature")
            with config.db_connect_sync() as db:
                dev.insert_device_feature(db, data_list)
        else:
            error_msg = "Both name description, and access needed"  
    return await render_response(request, error_msg)  
    
    # global db
    # error_msg = ''
    # if request.method == "POST":
        # data = await request.post()
        # action = data.get("action")
        # print("action", action)
        # (cmd,id) = action.split("/")
        # # (cmd,id) = request.form["action"].split("/")
        # if cmd == "create_wifi":
            # db.update_manIP_feature(  
                # data["type"],
                # data["access"],
                # data["topic"],
                # data["on"],  
                # data["off"],
                # id, 
                # )
        # elif cmd == "delete":
            # db.delete_device(id)
    # return await render_response(request, error_msg)  

async def z2m_page(request):
    context = {
        "IPaddr": config.get_ip(),
        "nav_section": config.nav_section(raw=True)
    }
    # Force direct dictionary rendering
    return aiohttp_jinja2.render_template('zigbee2mqtt.html', request, context=context)

async def whoareyou(request):
    myhost = os.uname()[1]
    return web.Response(text=f"iam/{myhost}")
    
async def send_mqtt_publish(feature_rowid, true_or_false):
    print(f"send_mqtt_publish rowid[{feature_rowid}] [{true_or_false}]")
    async with config.db_connect() as db:
        async with db.execute("""
            select
                access,
                topic,
                true_value,
                false_value
                from mqtt_feature
                where rowid = ?
            """, (feature_rowid,))  as cursor:
            (access, 
            topic, 
            true_value, 
            false_value, 
            ) = await cursor.fetchone()
        #DB.get_feature_mqtt(feature_rowid)
    if true_or_false ==  "1":
        payload = true_value
    else:
        payload = false_value
    publish.single(topic, payload)
    return (topic,payload)
    
async def all_devices(request):
    error = ""
    if request.method == "POST":
        #global DB
        rowid=None
        update_IP = False
        data = await request.post()
        print("/all_devices action[%s]" % data["action"])
        action = data.get("action", "")
        parts = action.split("/")
        ## parts = request.form["action"].split("/")
        print("/all_devices action part 0 [%s]" % parts[0])
        if parts[0] == "send":
            (topic, payload) = send_mqtt_publish(parts[2], parts[1])
            error=f"Command {topic} > {payload} published"
        elif parts[0] == "zbrefresh":
            publish.single(config.ZIGBEE2MQTT_BRIDGE_REQUEST_DEVICES,"")
            error="ZigBee devices refreshing"
        elif parts[0] == "delete_old":
            # subscribe.simple(const.zigbee2mqtt_bridge_devices, hostname=message.our_ip_address())
            #db.delete_marked_devices()
            async with config.db_connect() as db:
                    await db.execute('delete from mqtt_device where date = 0')
            error="marked zero-date devices removed"
        elif parts[0] == "iprefresh":
            publish.single(mqtt_hello.hello_request_topic) 
            error="Auto IP devices refreshed"
        elif parts[0] == 'delete':
            #DB.delete_device(parts[2])
            async with config.db_connect() as db:
                await db.execute("delete from mqtt_device where friendly_name = ?", (parts[2],))
        # elif parts[0] == "manIP":
            # update_IP = True
            # rowid = parts[1]
        else:
            error="unknown request"
    return await render_response(request, error) #,  manIP_rowid=rowid) #update_ip=update_IP,)
    # return render(msg, update_ip=update_IP,manIP_rowid=rowid)

# async def all_devices(request):
    # msg = ""
    # update_IP = False
    # rowid = None
    # if request.method == "POST":
        # data = await request.post()
        # action = data.get("action", "")
        # parts = action.split("/")
        # if parts[0] == 'delete':
            # db.delete_device(parts[1])
        # elif parts[0] == "manIP":
            # update_IP = True
            # rowid = parts[1]
    # return await render_response(request, msg, update_ip=update_IP, manIP_rowid=rowid)

# 3. App Setup
app = web.Application()

# Setup Jinja2 (Points to a folder named 'templates')
aiohttp_jinja2.setup(app, loader=jinja2.FileSystemLoader('./templates'))
app.router.add_static('/static/', path='static', name='static')
app.add_routes([
    web.get('/', render_index),
    web.get('/whoareyou', whoareyou),
    web.get('/create_IP_device', create_IP_device),
    web.post('/create_IP_device', create_IP_device),
    web.get('/all_devices', all_devices),
    web.post('/all_devices', all_devices),
    web.get('/zigbee2mqtt', z2m_page),
    web.post('/zigbee2mqtt', z2m_page),
])

# def task(fauxmo):
    # global fauxmo_task
    # global DB
    # global msg
# #    global MAIN_Q

    # DB=database.database()
    
    # DB_NAME =   config.DB_NAME
 # #   MAIN_Q = queue.Queue() 
    
    # msg = message.message(MAIN_Q, my_parent=my_name)
    # msg.subscribe(config.ZIGBEE2MQTT_BRIDGE_DEVICES)
    # msg.publish(mqtt_hello.hello_request_topic, my_name)
    # fauxmo_task = fauxmo
    # # os.nice(-1)
    # print("Starting http server...")
    # try:
        # web.run_app(app, port=OUR_PORT)
        # print("http_server.serve_forever we should not get here")
    # except Exception as e:
        # print("Error during web.run_app:", e)
    
if __name__ == '__main__':
    #DB=database.database()
    web.run_app(app, port=OUR_PORT)
