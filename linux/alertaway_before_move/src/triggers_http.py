# MIT licence copyright 2026 Jim Dodgen
#
import re
import multiprocessing
import aiohttp_jinja2
import jinja2
from aiohttp import web
#import database
import restart_service
import http_common as config

DB_NAME =   config.DB_NAME
OUR_PORT =  config.TRIGGERS_PORT
NAV =       config.nav_section()

watch_dog_queue = None
xprint = print # copy print
my_name = "[trigger_http]"
def print(*args, **kwargs): # replace print
    #return  # comment/uncomment to turn print on off
    # do whatever you want to do
    #xprint('statement before print')
    xprint(my_name, *args, **kwargs) # the copied real print

# --- DATABASE SETUP ---
# async def init_db(app):
    # # Open connection once at startup
    # db = database.database(row_factory=True)
    # app['db'] = db
    
# async def close_db(app):
    # app['db'].close()

# --- THE MAIN HANDLER ---
async def trigger_manager(request):
    global watch_dog_queue
    #db = database.database(row_factory=True)
    context = {
        "triggers_here": "here",
        "triggers_msg": "",
    }
    # 1. Handle Form Actions (POST)
    if request.method == "POST":
        form = await request.post()
        print("form\n", form)
        action = form.get("action", "")
        print("action [%s]" % (action,))
        # Logic for "Set timer"
        if action == "Create trigger":
            selected_pub = form.get("selected_pub")
            selected_sub = form.get("selected_sub")
            print("selected_pub", selected_pub)
            print("selected_sub", selected_sub)
            if selected_pub and selected_sub:
                (pub_mqtt_feature_id, pub_topic, pub_payload) = selected_pub.split("|")
                (sub_mqtt_feature_id, sub_topic, sub_payload) = selected_sub.split("|")
                async with config.db_connect() as db:
                    await db.execute("""
                    INSERT INTO triggers (
                        sub_mqtt_feature_id, 
                        sub_payload, 
                        pub_mqtt_feature_id, 
                        pub_payload
                    ) VALUES (?, ?, ?, ?)
                """, (
                        pub_mqtt_feature_id, # we sub scribe to this
                        #pub_topic, 
                        pub_payload,
                        sub_mqtt_feature_id, # we then publish to this
                        #sub_topic,
                        sub_payload,
                    ))

            else:
                context["trigger_msg"] = "ERROR:  you need a pub and a sub"
        # Logic for "Remove Timer"
        elif "Remove Trigger:" in action:
            print(action)
            match = re.search(r'Remove Trigger:(\d+)', action)
            if match:
                target_id = match.group(1)
                async with config.db_connect() as db:
                    await db.execute("DELETE FROM triggers WHERE rowid = ?", (target_id,))
        elif action == "Restart trigger Process":
            result = restart_service.restart("alertaway-triggers-daemon")
            context["trigger_msg"] = result
            # watch_dog_queue.put(["restarttriggertask", "restart"])

    #pubbys = db.get_publish_devices() 
    #context['pubs'] = pubbys
    #import pprint
    #pprint.pprint(f"devices that publish:{[dict(row) for row in pubbys]}")
    #context['subs'] = db.get_subscribe_devices() 
    async with config.db_connect() as db:
        async with db.execute("""
        select distinct
            mqtt_feature_id,
            -- source,
            topic,
            type,
            property,
            true_value,
            false_value
        from mqtt_feature
        left join mqtt_device on mqtt_feature.friendly_name = mqtt_device.friendly_name
        where  mqtt_feature.access = 'pub'
        and (
        (mqtt_device.source = "ZB" and type = "binary" )
         or
         mqtt_device.source != "ZB") 
        order by topic desc
        """) as cursor:
            context['pubs'] = await cursor.fetchall()
        async with db.execute("""
        select distinct
            mqtt_feature_id,
            -- source,
            topic,
            type,
            property,
            true_value,
            false_value
        from mqtt_feature
        left join mqtt_device on mqtt_feature.friendly_name = mqtt_device.friendly_name
        where  mqtt_feature.access = 'sub'
        and 
        (
            (
                mqtt_device.source = "ZB" and property = "state" 
                AND 
                type = "binary" 
                AND 
                topic like "%/set"
            )
            OR
            mqtt_device.source != "ZB"
        )
        order by topic desc
        """) as cursor:
            context['subs'] = await cursor.fetchall()
        async with db.execute("""
            select
                triggers.rowid,
                pub_feature.topic as ptopic,
                triggers.pub_payload,
                sub_feature.topic as stopic,
                triggers.sub_payload
                from triggers
                join mqtt_feature as sub_feature on sub_feature.mqtt_feature_id = triggers.sub_mqtt_feature_id
                join mqtt_feature as pub_feature on pub_feature.mqtt_feature_id = triggers.pub_mqtt_feature_id
                order by sub_feature.topic
            """) as cursor:
            cur_triggers = await cursor.fetchall()
    context['current_triggers'] = cur_triggers
    import pprint
    pprint.pprint(f"\ncurrent_triggers:{[dict(row) for row in cur_triggers]}\n")
    context["IPaddr"] = config.get_ip()
    context["nav_section"] = config.nav_section(raw=True)
    return aiohttp_jinja2.render_template('trigger.html', request, context)


def task(watch_dog_queue_in):
    global watch_dog_queue
    # --- APP ROUTING ---
    app = web.Application()
    aiohttp_jinja2.setup(app, loader=jinja2.FileSystemLoader('./templates'))
    app.router.add_static('/static/', path='static', name='static')
    
    # app.on_startup.append(init_db)
    # app.on_cleanup.append(close_db)

    app.add_routes([
        web.get('/', trigger_manager),
        web.post('/set_trigger', trigger_manager)
    ])
    watch_dog_queue = watch_dog_queue_in
    web.run_app(app, port=OUR_PORT)
     
# def start_http(watch_dog_queue):
    # p = multiprocessing.Process(target=task,  args=[watch_dog_queue])
    # p.start()
    # return p

if __name__ == "__main__":
    task(None)
