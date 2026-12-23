# MIT licence copyright 2026 jim dodgen
# built with the assistence of Google Gemini
# hard to get Gemini to do the tweeks  it gets lost.
# eventualy you need to make some mods
#
import asyncio
import aiohttp
from aiohttp import web
import aiohttp_jinja2
import jinja2
import aiosqlite
from yarl import URL
import http_common as config
import restart_service

DB_NAME =   config.DB_NAME
OUR_PORT =  config.EVENTS_PORT
message = ""
restart_needed = False

#
# --- EVENT HANDLERS ---
#
@aiohttp_jinja2.template('events.html')
async def main_page(request):
    global restart_needed
    form = await request.post()
    deleted_row = {}
    message = ""
    state = form.get("state", "")
    if (state == "restart"):
        print("restarting daemon")
        try:
            message = restart_service.restart("alertaway-send_emails_daemon")
            print(message)
        except Exception as e:
            message = e
        restart_needed = False
    elif (state == "save"):
        message = await handle_add_event(request)
        if message == None:
            restart_needed = True
    elif (state == "delete_edit"):
        deleted_row = await handle_delete_event(request)
        print(f"row {deleted_row}")
        restart_needed = True
    async with config.db_connect() as db:
        async with db.execute("""SELECT event_id,
            mqtt_feature.mqtt_feature_id as mqtt_feature_id,
            events_name,                 
            matching_payload,
            subject,                    
            body,
            only_on_change_of_payload,
            mqtt_feature.topic as topic
            FROM events 
            JOIN mqtt_feature on mqtt_feature.mqtt_feature_id = events.mqtt_feature_id""") as cursor:
            event_rows = await cursor.fetchall()
        async with db.execute("""SELECT * 
            FROM mqtt_feature 
            WHERE access = 'pub' 
            and true_value NOT like '%number%'""") as cursor:
            feature_rows = await cursor.fetchall()
    if restart_needed == True:
        message = "Do not forget to restart Daemon"
    return {
        'events': event_rows,
        "features": feature_rows,
        'query': deleted_row,
        "nav_section": config.nav_section(raw=True),
        "msg": message,
        }

async def handle_add_event(request):
    data = await request.post()
    print("request data: >>", data)
    # Convert 'true'/'false' strings from form to integers for SQLite
    #on_change = 1 if data.get('only_on_change_of_payload') == 'true' else 0
    print(f'refill_topic_id: {data.get("refill_topic_id")}')
    try:
        selected_feature = int(data.get("refill_topic_id"))
    except Exception as e:
        return "No feature selected"

    async with config.db_connect() as db:
        async with db.execute("SELECT * FROM mqtt_feature WHERE mqtt_feature_id = ?", (selected_feature,)) as cursor:
            mqtt_feature = await cursor.fetchone()
        matching_payload = mqtt_feature['true_value']  if data.get("on_or_off","on") == "on" else mqtt_feature['false_value']
        events_name = data.get("events_name", "").strip()
        if not events_name:
            # Field is missing, empty, or contains only whitespace
            return "Event name is required"
        print("selected feature: >>", dict(mqtt_feature))
        message = None
        try:
            print("matching_payload:", matching_payload)
            print("events_name:", events_name)
            await db.execute("""
                INSERT INTO events (mqtt_feature_id, events_name, matching_payload, 
                                   subject, body, only_on_change_of_payload) 
                VALUES (?, ?, ?, ?, ?, ?)""",
                (selected_feature,
                 events_name, 
                 matching_payload,
                 data.get('subject', "no subject"), 
                 data.get('body',""),
                 data.get('only_on_change_of_payload',"0"),) 
            )
            await db.commit()
        except aiosqlite.IntegrityError as e:
            message = f"insert failed {e}"
    return message
    
    #raise web.HTTPFound('/events')

async def handle_delete_event(request):
    data = await request.post()
    event_id = data.get('event_id')
    print(f"deleteing: {event_id}")
    async with config.db_connect(row_factory = False) as db:
        db.row_factory = aiosqlite.Row
        # Fetch data to refill before it's gone
        async with db.execute("""
            SELECT event_id,
            mqtt_feature.mqtt_feature_id as mqtt_feature_id,
            events_name,                 
            matching_payload,
            true_value,
            false_value,
            subject,                    
            body,
            mqtt_feature.topic as topic,
            only_on_change_of_payload
            FROM events 
            JOIN mqtt_feature on mqtt_feature.mqtt_feature_id = events.mqtt_feature_id
            WHERE event_id=?""", 
            (event_id,)) as cursor:
            row = await cursor.fetchone()
        await db.execute("DELETE FROM events WHERE event_id = ?", (event_id,))
        await db.commit()

    if row:
        # Redirect back with query params to pre-fill the form
        return dict(row)
        # return web.HTTPFound(
            # f"/events?refill_name={row['events_name']}&refill_topic={row['topic']}&refill_payload={row['matching_payload']}"
            # f"&refill_subj={row['subject']}&refill_body={row['body']}&default_refill_feature_id={row['mqtt_feature_id']}"
        # )
    #return web.HTTPFound('/events')
    return {}

# async def handle_test_http(request):
    # """Triggers an external HTTP request from the server side"""
    # test_url = "http://httpbin.org"
    
    # # Use ClientSession for asynchronous outbound calls
    # async with aiohttp.ClientSession() as session:
        # async with session.get(test_url) as resp:
            # status = resp.status
            # text = await resp.text()
            # print(f"External call to {test_url} returned {status}")
            
    # # Return a response or redirect back to the dashboard
    # return web.Response(text=f"HTTP Request to {test_url} succeeded with status {status}")
    
async def handle_run_event(request):
    data = await request.post()
    e_name = data.get('events_name')
    
    # Optional: Look up the event details from the DB using e_name
    async with config.db_connect(row_factory = False) as db:
        async with db.execute("SELECT mqtt_topic, subject FROM events WHERE events_name = ?", (e_name,)) as cursor:
            row = await cursor.fetchone()
            if row:
                topic, subject = row
                print(f"Running action for {e_name} (Topic: {topic})")
                
                # Perform your external HTTP call here
                async with aiohttp.ClientSession() as session:
                    # Example: Sending the event name to an external service
                    async with session.post("http://httpbin.org", json={"event": e_name, "subj": subject}) as resp:
                        print(f"External call status: {resp.status}")

    # Redirect back so the user doesn't leave the page
    raise web.HTTPFound('/events')

@aiohttp_jinja2.template('manage_event.html')
async def handle_manage_view(request):
    global restart_needed
    event_id    = request.query.get('event_id') # from events.html
    events_name = request.query.get('events_name') # from events.html
    print("manage_event events_name", events_name)
    print("manage_event event_id", event_id)
    async with config.db_connect(row_factory = False) as db:
        # 1. Get all available options
        async with db.execute("SELECT camera_name FROM cameras") as c:
            all_cameras = [r[0] for r in await c.fetchall()]
        async with db.execute("SELECT emailaddr_name FROM emailaddr") as e:
            all_emails = [r[0] for r in await e.fetchall()]
        # 2. Get currently linked options
        async with db.execute("SELECT camera_name FROM cameras_in_events WHERE event_id=?", (event_id,)) as c:
            linked_cameras = [r[0] for r in await c.fetchall()]
        async with db.execute("SELECT emailaddr_name FROM emailaddr_in_events WHERE event_id=?", (event_id,)) as e:
            linked_emails = [r[0] for r in await e.fetchall()]
    restart_needed = True
    return {
        'events_name':      events_name,
        'event_id':         event_id,
        'all_cameras':      all_cameras,
        'all_emails':       all_emails,
        'linked_cameras':   linked_cameras,
        'linked_emails':    linked_emails,
        "nav_section": config.nav_section(raw=True)
    }
    
async def handle_update_links(request):
    data = await request.post()
    events_name = data.get('events_name')
    event_id = data.get('event_id')
    print("handle_update_links event_id", event_id)
    # getall returns multiple values for the same key (checkboxes)
    selected_cameras = data.getall('cameras', [])
    selected_emails =  data.getall('emails', [])
    async with config.db_connect(row_factory = False) as db:
        # Clear existing links for this event
        await db.execute("DELETE FROM cameras_in_events WHERE event_id=?", (event_id,))
        await db.execute("DELETE FROM emailaddr_in_events WHERE event_id=?", (event_id,))
        # Insert new links
        for c in selected_cameras:
            await db.execute("INSERT INTO cameras_in_events VALUES (?, ?)", (event_id, c))
        for e in selected_emails:
            print("selected_cameras:",e)
            await db.execute("INSERT INTO emailaddr_in_events VALUES (?, ?)", (event_id, e))
        await db.commit()
    raise web.HTTPFound('/')



# async def restart_daemon(request):
  # print("restarting daemon")
  # result = restart_service.restart("alertaway-send_emails_daemon")
  # print(result)
  # url = URL("/events").with_query(msg=str(result))
  # return web.HTTPFound(url)
    
# here we go !
# Store the IP once when the app starts
app = web.Application()
message = ''
# Setup Jinja2 (Tells 'app' where your HTML files are)
aiohttp_jinja2.setup(app, loader=jinja2.FileSystemLoader('./templates'))
app.router.add_static('/static/', path='static', name='static')
# Define your routes (Tells 'app' which URL runs which function)
app.add_routes([
    web.get('/',          main_page),
    web.post('/',         main_page),
    # web.get('/events',          main_page),
    # web.post('/events/add',     handle_add_event),
    # web.post('/events/delete',  handle_delete_event),
    #web.post('/test-http',      handle_test_http)
    web.post('/manage',          handle_manage_view),
    web.get('/manage',          handle_manage_view),
    web.post('/update-links',   handle_update_links),
    # web.post('/run-event',      handle_run_event),
    # web.post("/events/restart", restart_daemon)
])

# 4. Start the server
if __name__ == '__main__':
    #import database
    #database.load_test_data()
    web.run_app(app, port=OUR_PORT)
