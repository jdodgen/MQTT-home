# MIT licence copyright 2026 Jim Dodgen

import re
# import aiosqlite
import multiprocessing
import aiohttp_jinja2
import jinja2
from aiohttp import web
from datetime import datetime
#import database
# import const
import restart_service
import http_common as config
import timers_tools

DB_NAME =   config.DB_NAME
OUR_PORT =  config.TIMERS_PORT
NAV =       config.nav_section() # static
MY_IP = config.get_ip()
restart_needed = False

watch_dog_queue = None
xprint = print # copy print
my_name = "[timer_http]"
def print(*args, **kwargs): # replace print
    #return  # comment/uncomment to turn print on off
    # do whatever you want to do
    #xprint('statement before print')
    xprint(my_name, *args, **kwargs) # the copied real print


# --- DATABASE SETUP ---
# async def init_db(app):
    # # Open connection once at startup
    # # db = database.database(row_factory=True)
    # #  best to stay with one sqlite instance  not using ### db = await aiosqlite.connect("automation.db")
    # # db.row_factory = aiosqlite.Row  # Access columns by name: row['desc']
    # app['db'] = db
    
# async def close_db(app):
    # app['db'].close()

# --- THE MAIN HANDLER ---
async def timer_manager(request):
    global restart_needed
    timetools = timers_tools.tools()
    sunrise_str, sunset_str = timetools.get_sunrise_sunset_str()
    result = ""

    # 1. Handle Form Actions (POST)
    if request.method == "POST":
        form = await request.post()
        state = form.get("state", "")

        if state == "Create timer":
            mqtt_feature_id = form.get("mqtt_feature_id")
            days_str = ",".join(form.getall("TIMED:days", []))

            if mqtt_feature_id and days_str:
                restart_needed = True
                is_start_fixed = form.get("TIMED:start") == "Fixed"
                is_stop_fixed = form.get("TIMED:stop") == "Fixed"

                async with config.db_connect() as db:
                    await db.execute("""
                        INSERT INTO timers (
                            mqtt_feature_id, days, start_type, stop_type,
                            start_hour, start_minute, start_offset,
                            stop_hour, stop_minute, stop_offset, invert, state
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        mqtt_feature_id, days_str,
                        form.get("TIMED:start"), form.get("TIMED:stop"),
                        form.get("TIMED:starthour") if is_start_fixed else 0,
                        form.get("TIMED:startminute") if is_start_fixed else 0,
                        form.get("TIMED:startoffset") if not is_start_fixed else 0,
                        form.get("TIMED:stophour") if is_stop_fixed else 0,
                        form.get("TIMED:stopminute") if is_stop_fixed else 0,
                        form.get("TIMED:stopoffset") if not is_stop_fixed else 0,
                        int(form.get("TIMED:invert", "0")),
                        form.get("TIMED:state"),
                    ))
            else:
                result = "ERROR: no device checked or no days checked"

        elif state.startswith("Remove Timer:"):
            match = re.search(r"Remove Timer:(\d+)", state)
            if match:
                restart_needed = True
                async with config.db_connect() as db:
                    await db.execute("DELETE FROM timers WHERE rowid = ?", (match.group(1),))

        elif state == "Restart Timer Daemon":
            restart_needed = False
            result = restart_service.restart("alertaway-timers-daemon")

    # 2. Fetch UI Data (Inline SQL)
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
            alerts = await cursor.fetchall()
            
        async with db.execute('''select
            timer_id,
            timers.mqtt_feature_id as mqtt_feature_id,
            mqtt_feature.topic as topic,
            mqtt_feature.true_value as true_value,
            mqtt_feature.false_value as false_value,
            days,
            start_type,
            start_hour,
            start_minute,
            start_offset,
            stop_type,
            stop_hour,
            stop_minute,
            stop_offset,
            invert
            from timers
            join mqtt_feature on mqtt_feature.mqtt_feature_id = timers.mqtt_feature_id
            order by topic''')as cursor:
            timed_alerts = await cursor.fetchall()
            

    context = {
        "timers_here": "here",
        "timer_msg": result if not restart_needed else "Do not forget to restart Daemon",
        "sunrise_str": sunrise_str,
        "sunset_str": sunset_str,
        "time_now": datetime.now().strftime("%H:%M"),
        "debug": "",
        "alerts": alerts,
        "timed_alerts": timed_alerts,
        "IPaddr": MY_IP,
        "nav_section": config.nav_section(raw=True),
    }
    return aiohttp_jinja2.render_template("timers.html", request, context)

# async def old_timer_manager(request):
    # global restart_needed
    # watch_dog_queue
    # db = database.database(row_factory=True) 
    # result = ""
    # timetools = timers_tools.tools()
    # (sunrise_str, sunset_str) = timetools.get_sunrise_sunset_str()
    # context = {
        # "timers_here": "here",
        # "timer_msg": "",
        # "sunrise_str": sunrise_str,
        # "sunset_str": sunset_str,
        # "time_now": datetime.now().strftime("%H:%M"),
        # "debug": ""
    # }
    # # 1. Handle Form Actions (POST)
    # if request.method == "POST":
        # form = await request.post()
        # #print("form\n", form)
        # state = form.get("state", "")
        # print("state [%s]" % (state,))
        # # Logic for "Set timer"
        # if state == "Create timer":
            # restart_needed = True
            # mqtt_feature_id = form.get("mqtt_feature_id")
            # # print(f"create timer mqtt_feature_id {mqtt_feature_id}")
            # days_list = form.getall("TIMED:days", [])
            # days_str = ",".join(days_list)
            # print(f"processing new timer: days_list[{days_str} mqtt_feature_id[{mqtt_feature_id}]")
            
            # if mqtt_feature_id and days_str:
                # # Setup time logic
                # is_start_fixed = form.get("TIMED:start") == "Fixed"
                # is_stop_fixed = form.get("TIMED:stop") == "Fixed"
                # #(topic, true_value, false_value) = db.get_device_info(mqtt_feature_id)
                # #print("[%s][%s]{%s]" % (topic, true_value, false_value))
                # db.con.execute("""
                    # INSERT INTO timers (
                        # mqtt_feature_id, 
                        # --topic, 
                        # --true_value, 
                        # --false_value, 
                        # days, 
                        # start_type, 
                        # stop_type, 
                        # start_hour, 
                        # start_minute, 
                        # start_offset, 
                        # stop_hour, 
                        # stop_minute, 
                        # stop_offset,
                        # invert, 
                        # state
                    # ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                # """, (
                    # mqtt_feature_id,
                    # #topic, 
                    # #true_value, 
                    # #false_value, 
                    # days_str, 
                    # form.get("TIMED:start"), 
                    # form.get("TIMED:stop"),
                    # form.get("TIMED:starthour") if is_start_fixed else 0,
                    # form.get("TIMED:startminute") if is_start_fixed else 0,
                    # form.get("TIMED:startoffset") if not is_start_fixed else 0,
                    # form.get("TIMED:stophour") if is_stop_fixed else 0,
                    # form.get("TIMED:stopminute") if is_stop_fixed else 0,
                    # form.get("TIMED:stopoffset") if not is_stop_fixed else 0,
                    # int(form.get("TIMED:invert", "0")),
                    # form.get("TIMED:state")
                # ))
                # db.con.commit()
                # #result = " Don't forget to restart timer process"
            # else:
                # result = "ERROR:  no device checked or no days checked"
        # # Logic for "Remove Timer"
        # elif "Remove Timer:" in state:
            # restart_needed = True
            # match = re.search(r'Remove Timer:(\d+)', state)
            # if match:
                # target_id = match.group(1)
                
                # db.con.execute("DELETE FROM timers WHERE rowid = ?", (target_id,))
                # db.con.commit()
                # #result = " Don't forget to restart timer process"
        # elif state == "Restart Timer Daemon":
            # restart_needed = False
            # result = restart_service.restart("alertaway-timers-daemon")
            # print(result)
           # #  watch_dog_queue.put(["restarttimertask", "restart"])

    # # 2. Fetch Data for the UI (Always happens for GET and after POST)
    # # Fetch available alerts for the <select> box
    # #cursor = db.execute("SELECT * FROM devices") # Adjust table name as needed
    # context['alerts'] = db.get_subscribe_devices() # await cursor.fetchall()

    # # Fetch existing timers for the bottom table
    # # cursor = db.execute("SELECT rowid, * FROM timed_events")
    # context['timed_alerts'] = db.get_all_timers() #cursor.fetchall()
    # context["IPaddr"] = MY_IP
    # context["timer_msg"] = result if restart_needed == False else "Do not forget to restart Daemon"
    
    # context["nav_section"] = config.nav_section(raw=True)
    # db.close()
    # return aiohttp_jinja2.render_template('timers.html', request, context)

# --- APP ROUTING ---
app = web.Application()

# common stuff 
aiohttp_jinja2.setup(app, loader=jinja2.FileSystemLoader('./templates'))
app.router.add_static('/static/', path='static', name='static')

#app.on_startup.append(init_db)
#app.on_cleanup.append(close_db)

# local stuff 
app.add_routes([
    web.get('/', timer_manager),
    web.post('/set_timer', timer_manager)
])

def task(watch_dog_queue_in):
    global watch_dog_queue
    watch_dog_queue = watch_dog_queue_in
    web.run_app(app, port=OUR_PORT)

if __name__ == "__main__":
    web.run_app(app, port=OUR_PORT)
