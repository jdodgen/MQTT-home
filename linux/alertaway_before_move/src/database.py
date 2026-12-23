# database.py
import sqlite3
# from paho.mqtt.client import Client
# import const
# import os
# import json
# import logging
import time
from textwrap import wrap

#
# conditional print
import os
my_name = os.path.basename(__file__).split(".")[0]
xprint = print # copy print
def print(*args, **kwargs): # replace print
    return
    xprint("["+my_name+"]", *args, **kwargs) # the copied real print
#
#
database_schema="""
PRAGMA foreign_keys = OFF;
DROP TABLE IF EXISTS mqtt_device;
CREATE TABLE mqtt_device (
    friendly_name TEXT PRIMARY KEY,
    description TEXT,
    source TEXT, -- "zigbee", "IP", "manual", etc.
    date  INTEGER DEFAULT (unixepoch())
);

DROP TABLE IF EXISTS mqtt_feature;
CREATE TABLE mqtt_feature (
    mqtt_feature_id INTEGER PRIMARY KEY,
    friendly_name TEXT NOT NULL,
    property TEXT,  -- state 
    description TEXT,
    type TEXT,  -- binary, numeric, etc
    access TEXT,  -- device "pub"lishes this or "sub"scribes to this
    topic TEXT NOT NULL,
    true_value TEXT, -- also other values
    false_value TEXT,
    
    -- Hidden fingerprint column that catches NULL duplicates
    _fingerprint TEXT GENERATED ALWAYS AS (
        friendly_name || '|' || 
        COALESCE(property, '') || '|' || 
        COALESCE(description, '') || '|' || 
        COALESCE(type, '') || '|' || 
        COALESCE(access, '') || '|' || 
        topic || '|' || 
        COALESCE(true_value, '') || '|' || 
        COALESCE(false_value, '')
    ) STORED UNIQUE,
    
    FOREIGN KEY (friendly_name) REFERENCES mqtt_device (friendly_name) ON DELETE CASCADE
);

DROP TABLE IF EXISTS timers;
CREATE TABLE timers (
    timer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    mqtt_feature_id INTEGER NOT NULL,
    --topic TEXT NOT NULL,
    --true_value TEXT NOT NULL,  
    --false_value TEXT,    
    days TEXT,                    
    start_type TEXT,              
    start_hour INTEGER,           
    start_minute INTEGER,         
    start_offset INTEGER,         
    stop_type TEXT,               
    stop_hour INTEGER,            
    stop_minute INTEGER,          
    stop_offset INTEGER,          
    time_to_stop TEXT,            
    time_to_start TEXT,           
    seconds_from_midnight INTEGER,
    invert INTEGER DEFAULT 0,
    state INTEGER DEFAULT 0,
    FOREIGN KEY (mqtt_feature_id) 
        REFERENCES mqtt_feature (mqtt_feature_id) 
        ON DELETE CASCADE
);

DROP TABLE IF EXISTS triggers;
CREATE TABLE triggers (
    sub_mqtt_feature_id INTEGER,
    sub_payload TEXT NOT NULL, -- if it matches this true_value...
    pub_mqtt_feature_id INTEGER,
    pub_payload TEXT NOT NULL, -- ...with this true_value payload
    PRIMARY KEY (sub_mqtt_feature_id, sub_payload, pub_mqtt_feature_id, pub_payload)
    FOREIGN KEY (sub_mqtt_feature_id) 
        REFERENCES mqtt_feature (mqtt_feature_id) 
        ON DELETE CASCADE,
    FOREIGN KEY (pub_mqtt_feature_id) 
        REFERENCES mqtt_feature (mqtt_feature_id) 
        ON DELETE CASCADE
);

DROP TABLE IF EXISTS voice_device;
CREATE TABLE voice_device ( -- was wemo (
    id INTEGER PRIMARY KEY,
    mqtt_feature_id INTEGER,  
    voice_name TEXT UNIQUE, 
    port INTEGER UNIQUE,   
    -- friendly_name TEXT,          
    -- property TEXT,
    topic TEXT,
    true_value,
    handler,   -- "wemo" or "hue" 
    qos INTEGER DEFAULT 0,
    retain INTEGER DEFAULT 0,
    FOREIGN KEY (mqtt_feature_id) 
        REFERENCES mqtt_feature (mqtt_feature_id) 
        ON DELETE CASCADE
);

DROP TABLE IF EXISTS cameras;
CREATE TABLE cameras (
    camera_name TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    user TEXT,
    password TEXT,
    rotate INTEGER DEFAULT 0
);

DROP TABLE IF EXISTS emailaddr;
CREATE TABLE emailaddr (
    emailaddr_name TEXT PRIMARY KEY, 
    email_address TEXT NOT NULL      
);

DROP TABLE IF EXISTS events;
CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    mqtt_feature_id INTEGER, 
    events_name TEXT,                 
    -- mqtt_topic TEXT NOT NULL,   
    -- true_value,              
    matching_payload TEXT,
    only_on_change_of_payload INTEGER DEFAULT 1, 
    subject TEXT,                    
    body TEXT,                    
    -- UNIQUE (events_name, matching_payload),
    UNIQUE (events_name), -- Required so junction tables can bind to event name alone
    FOREIGN KEY (mqtt_feature_id) 
        REFERENCES mqtt_feature (mqtt_feature_id) 
        ON DELETE CASCADE
);

DROP TABLE IF EXISTS cameras_in_events;
CREATE TABLE cameras_in_events (
    event_id INTEGER,
    camera_name TEXT,
    PRIMARY KEY (event_id, camera_name),
    FOREIGN KEY (event_id) 
        REFERENCES events (event_id) 
        ON DELETE CASCADE,
    FOREIGN KEY (camera_name) 
        REFERENCES cameras (camera_name) 
        ON DELETE CASCADE
);

DROP TABLE IF EXISTS emailaddr_in_events;
CREATE TABLE emailaddr_in_events (
    event_id TEXT,
    emailaddr_name TEXT,
    PRIMARY KEY (event_id, emailaddr_name),
    FOREIGN KEY (event_id) 
        REFERENCES events (event_id) 
        ON DELETE CASCADE,
    FOREIGN KEY (emailaddr_name) 
        REFERENCES emailaddr (emailaddr_name) 
        ON DELETE CASCADE
);

drop table if exists config;
CREATE TABLE IF NOT EXISTS config ( -- this is a singleton
    id INTEGER PRIMARY KEY CHECK (id = 0),
    alive_interval INTEGER DEFAULT 30,
    publish  TEXT DEFAULT "home/alertaway/power",
    -- zigbee_refresh_seconds INTEGER default 30,
    -- local broker mosquitto
    cloud_broker_ip TEXT DEFAULT NULL,
    cloud_broker_port INTEGER DEFAULT 8883,
    cloud_broker_ssl  INTEGER DEFAULT TRUE,
    cloud_broker_user TEXT DEFAULT NULL,
    cloud_broker_password TEXT DEFAULT NULL,
    cloud_broker_mqtt_keepalive INTEGER default 120,
    cloud_broker_forwards TEXT DEFAULT '[\"home/+/+/power\"]' CHECK (json_valid(cloud_broker_forwards)),
    cloud_broker_subscribes TEXT DEFAULT NULL CHECK (json_valid(cloud_broker_forwards)),
    --- 
    gmail_password  TEXT DEFAULT NULL,
    gmail_user  TEXT DEFAULT NULL,
    lat_long TEXT DEFAULT "34.205784113638906, -117.14381968362446"
);
INSERT or ignore INTO config (id) VALUES (0);  -- this is a singleton
PRAGMA foreign_keys = ON;
"""

# class database:
    # def __init__(self, row_factory=True):
        # import http_common as const
        # print(const.DB_NAME)
        # self.con = sqlite3.connect(const.DB_NAME, timeout=const.DB_TIMEOUT)
        # self.con.execute("PRAGMA foreign_keys = ON;")
        # #self.con.execute("PRAGMA full_column_names = 1;")
        # print("working directory[%s]" % os.getcwd())
        # if row_factory:
            # self.con.row_factory=sqlite3.Row
        # cur = self.con.cursor()
        # try:  # see if  db exists
            # cur.execute("select rowid from mqtt_device")
            # cur.close()
        # except:
            # cur.close()
            # initialize(self.con)

    # def __del__(self):
        # try:
            # self.con.commit()
            # self.con.close()
        # except:
            # pass

    # def close(self):
        # self.con.commit()
        # self.con.close()

    # def replace_password(self, pw):
        # if pw == "":
            # return False
        # cur = self.con.cursor()
        # status = True
        # try:
            # cur.execute("""
            # insert or replace into password (password) values (?)""",
                # (pw,))
        # except:
            # status = False
        # cur.close()
        # self.con.commit()
        # return status

    # def get_devices_for_wemo(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select distinct
            # mqtt_feature.rowid,
            # mqtt_device.friendly_name,
            # mqtt_device.description,
            # mqtt_feature.property,
            # mqtt_feature.description,
            # mqtt_feature.topic,
            # mqtt_feature.true_value,
            # mqtt_feature.false_value
            # from mqtt_feature
            # join mqtt_device on mqtt_feature.friendly_name = mqtt_device.friendly_name
            # -- where mqtt_feature.access = "sub" and (type = 'binary' or type = 'momentary')
            # order by mqtt_feature.friendly_name, mqtt_feature.property desc
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_fauxmo_devices(self):
        # cur = self.con.cursor()
        # where = ''
        # cur.execute("""
        # select
            # port,
            # voice_name,
            # mqtt_feature.topic,
            # mqtt_feature.true_value,
            # mqtt_feature.false_value,
            # qos,
            # retain
        # from voice_device
        # join mqtt_feature on mqtt_feature.mqtt_feature_id = voice_device.mqtt_feature_id
        # where voice_device.handler = "wemo"
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_all_features(self):
        # cur = self.con.cursor()
        # query = """
        # select
            # friendly_name,
            # property,
            # description,
            # type,
            # access,
            # topic,
            # true_value,
            # false_value
        # from mqtt_feature
        # order by friendly_name, property
        # """
        # cur.execute(query)
        # all = cur.fetchall()
        # print(all)
        # cur.close()
        # return all

    # def get_all_devices_features(self):
        # cur = self.con.cursor()
        # query = """
        # select
            # mqtt_feature.mqtt_feature_id,
            # mqtt_device.friendly_name,
            # mqtt_device.description as device_description,
            # strftime('%Y-%m-%d', mqtt_device.date, 'unixepoch', 'localtime') as date,
            # mqtt_feature.property,
            # mqtt_feature.description,
            # mqtt_feature.type,
            # mqtt_feature.access,
            # mqtt_feature.topic,
            # mqtt_feature.true_value,
            # mqtt_feature.false_value
        # from mqtt_device
        # left join mqtt_feature on mqtt_feature.friendly_name = mqtt_device.friendly_name
        # order by mqtt_feature.friendly_name, mqtt_feature.access desc
        # """
        # #print(query)
        # cur.execute(query)
        # all = cur.fetchall()
        # #print(all)
        # cur.close()
        # return all

    # def get_manIP_device(self, rowid):
        # if rowid == None:
            # return None
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # mqtt_feature.rowid,
            # mqtt_device.friendly_name,
            # mqtt_feature.property,
            # mqtt_feature.type,
            # mqtt_feature.topic,
            # mqtt_feature.true_value,
            # mqtt_feature.false_value,
            # mqtt_feature.access
            # from mqtt_device
            # left join mqtt_feature on mqtt_feature.friendly_name = mqtt_device.friendly_name
            # where mqtt_feature.rowid = ?
        # """, (rowid,))
        # rec = cur.fetchone()
        # print(all)
        # cur.close()
        # return rec

    # def update_manIP_feature(self,
            # value_type,
            # access,
            # topic,
            # true_value,
            # false_value,
            # rowid,
            # ):
        # cur = self.con.cursor()
        # print("database: topic", type(topic))
        # cur.execute("""update mqtt_feature
            # set type    = ?,
            # access      = ?,
            # topic   = ?,
            # true_value  = ?,
            # false_value = ?
            # where rowid = ?
            # """,(value_type,
                # access,
                # topic,
                # true_value,
                # false_value,
                # rowid,
            # ))
        # cur.close()
        # self.con.commit()

    # def get_wemo(self, row_id):
        # cur = self.con.cursor()
        # cur.execute("""
        # select wemo.rowid,
            # voice_name,
            # port,
            # mqtt_feature.rowid,
            # mqtt_device.friendly_name,
            # mqtt_feature.property,
            # qos,
            # retain
        # from wemo
        # left join mqtt_device on mqtt_device.friendly_name = wemo.friendly_name
        # left join mqtt_feature on mqtt_device.friendly_name = mqtt_feature.friendly_name
            # and mqtt_feature.property = wemo.property
            # and mqtt_feature.topic = wemo.topic
        # where wemo.rowid = ?
            # """, (row_id,))
        # rec = cur.fetchone()
        # cur.close()
        # return rec
        
    # def delete_marked_devices(self):
        # cur = self.con.cursor()
        # try:
            # cur.execute('delete from mqtt_device where date = 0')
        # except:
            # print("delete_markerd_devices failed")
        # cur.close()
        # self.con.commit()

    # def mark_zb_devices_for_deletion(self):
        # cur = self.con.cursor()
        # try:
            # #cur.execute('''delete from mqtt_feature where mqtt_feature.friendly_name in
            # #                (select mqtt_device.friendly_name from mqtt_device where source = \"ZB\")''')
            # cur.execute('update mqtt_device set date = 0 where source = "ZB"')
        # except:
            # print("mark_zb_devices_for_deletion failed")
        # cur.close()
        # self.con.commit()

    # def delete_device(self,friendly_name):
        # xprint(f"delete_feature = {friendly_name}")
        # cur = self.con.cursor()
        # try:
            # cur.execute("delete from mqtt_device where friendly_name = ?", (friendly_name,))
        # except:
            # print(f"problem deleting {friendly_name}")
        # cur.close()
        # self.con.commit()

    # def insert_or_ignore_device(self, description, name, source):
        # # first check to see if we have a major change
        # # notifiers may need this to reduce MQTT traffic
        # #
        # #
        # # we always update atleast for date
        # #
        # print("insert_or_ignore_device:", description, name, source)
        # cur = self.con.cursor()
        # cur.execute(
            # """
            # insert or ignore into mqtt_device
                # (description,
                # friendly_name,
                # source)
            # values (?,?,?)
            # """,
                # (description, name, source))
        # cur.close()
        # self.con.commit()
        # return

    # def insert_or_update_device(self, description, name, source):
        # cur = self.con.cursor()
        # cur.execute("select description from mqtt_device where friendly_name = ?", (name,))
        # row = cur.fetchone()
        # # new or reuse of a name, replace would fire cascade delete
        # if row is None or  row["description"] != description:
            # cur.execute(
                # """
                # insert or replace into mqtt_device
                    # (description,
                    # friendly_name,
                    # source)
                # values (?,?,?)
                # """,
                    # (description, name, source))
            # new = True
        # else: # exists, timestamp it
            # cur.execute("update mqtt_device set date = unixepoch() where friendly_name = ?", (name,))
            # new = False
        # cur.close()
        # self.con.commit()
        # return new

    # def get_all_devices(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select  distinct
            # friendly_name,
            # description,
            # source,
            # date
        # from mqtt_device
        # """)
        # all = cur.fetchall()
        # print(all)
        # cur.close()
        # return all

    # def decode_access(self,access):
        # published = True if (access & 1) else False
        # set         = True if (access & 2) else False
        # get         = True if (access & 4) else False
        # return (published, set, get)

    # def get_cursor(self):
        # #try:
        # cur = self.con.cursor()
        # #except:
        # #   self.con = sqlite3.connect(const.DB_NAME)
        # #   cur = self.con.cursor()
        # return cur

    # def insert_device_feature(self, data_list):
    # # data_list should be a list of tuples or dictionaries
        # print("insert_device_feature:")
        # cur = self.con.cursor()
        # query = """
            # INSERT OR IGNORE INTO mqtt_feature (
                # friendly_name, property, description, type,
                # access, topic, true_value, false_value
            # ) VALUES (
                # :friendly_name, :property, :description, :type,
                # :access, :topic, :true_value, :false_value
            # )
        # """
    # # Use executemany for bulk performance
        # cur.execute(query, data_list)
        # if cur.rowcount > 0:
            # print(f"insert_device_feature Success! Inserted row with ID: {cur.lastrowid}")
        # else:
            # print("insert_device_feature Failure: No rows were inserted.")
        # self.con.commit()
        # return cur.rowcount

    # def get_feature_mqtt(self, rowid):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # access,
            # topic,
            # true_value,
            # false_value
            # from mqtt_feature
            # where rowid = ?
        # """, (rowid,))
        # rec = cur.fetchone()
        # cur.close()
        # #print("get_feature_mqtt returned [%s]" % (rec,))
        # return rec

    # def delete_wemo(self, row_id):
        # cur = self.con.cursor()
        # cur.execute("""
        # delete from wemo where rowid = ?
        # """, (row_id,))
        # cur.close()
        # self.con.commit()

    # def create_voice(self, voice_name, port, feature_row_id):
        # if voice_name == "":
            # return False
        # cur = self.con.cursor()
        # if not port:
            # cur.execute("""
            # select COALESCE(max(port),0)home_MQTT_devices
                # from wemo
            # """)
            # largest_port = cur.fetchone()[0]
            # cur.close()
            # print("current largest_port[%s]" % largest_port)
            # if  largest_port == 0:
                # port = const.BASE_FAXMO_PORT
            # else:
                # port = int(largest_port) + 1
            # cur = self.con.cursor()
        # status = True
        # try:
            # cur.execute("""
            # insert or replace into wemo (
               # voice_name,
               # port,
               # friendly_name,
               # property,
               # topic
               # )
                # select
                # ?,
                # ?,
                # mqtt_device.friendly_name,
                # mqtt_feature.property,
                # mqtt_feature.topic
                # from mqtt_feature
                # join  mqtt_device on mqtt_device.friendly_name = mqtt_feature.friendly_name
                # where mqtt_feature.rowid = ? """, (voice_name,  port, feature_row_id,))
        # except Exception as e:
            # print("create_voice failed,", e)
            # status = False
        # cur.close()
        # self.con.commit()
        # return status

    # def get_all_wemo(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
                # voice.rowid,
                # voice_name,
                # port,
                # mqtt_device.friendly_name,
                # mqtt_device.description,
                # mqtt_feature.topic,
                # mqtt_feature.true_value,
                # mqtt_feature.false_value
            # from voice_device
            # left join mqtt_device  on mqtt_device.friendly_name = wemo.friendly_name
            # left join mqtt_feature on mqtt_device.friendly_name = mqtt_feature.friendly_name
                    # and mqtt_feature.true_value = voice.true_value
                    # and mqtt_feature.topic = wemo.topic
            # --where mqtt_feature.access = "sub"
            # order by voice_name;
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_all_manual_device_names(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # mqtt_device.friendly_name,
            # mqtt_device.description
            # from mqtt_device
            # where mqtt_device.source = "manIP"
            # order by mqtt_device.friendly_name
        # """)
        # all = cur.fetchall()
        # cur.close()
        # #for e in all:
        # #   print(e)
        # return all

    # def get_publish_devices(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select distinct
            # mqtt_feature_id,
            # -- source,
            # topic,
            # type,
            # property,
            # true_value,
            # false_value
        # from mqtt_feature
        # left join mqtt_device on mqtt_feature.friendly_name = mqtt_device.friendly_name
        # where  mqtt_feature.access = 'pub'
        # and (
        # (mqtt_device.source = "ZB" and type = "binary" )
         # or
         # mqtt_device.source != "ZB") 
        # order by topic desc
        # """)
        # all = cur.fetchall()
        # cur.close()
        # #tuple_rows = [tuple(row) for row in all]
        # #xprint(tuple_rows)
        # return all

    # def get_subscribe_devices(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select distinct
            # mqtt_feature_id,
            # -- source,
            # topic,
            # type,
            # property,
            # true_value,
            # false_value
        # from mqtt_feature
        # left join mqtt_device on mqtt_feature.friendly_name = mqtt_device.friendly_name
        # where  mqtt_feature.access = 'sub'
        # and 
        # (
            # (
                # mqtt_device.source = "ZB" and property = "state" 
                # AND 
                # type = "binary" 
                # AND 
                # topic like "%/set"
            # )
            # OR
            # mqtt_device.source != "ZB"
        # )
        # order by topic desc
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_all_timers(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # timer_id,
            # timers.mqtt_feature_id as mqtt_feature_id,
            # mqtt_feature.topic as topic,
            # mqtt_feature.true_value as true_value,
            # mqtt_feature.false_value as false_value,
            # days,
            # start_type,
            # start_hour,
            # start_minute,
            # start_offset,
            # stop_type,
            # stop_hour,
            # stop_minute,
            # stop_offset,
            # invert
            # from timers
            # join mqtt_feature on mqtt_feature.mqtt_feature_id = timers.mqtt_feature_id
            # order by topic
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_all_triggers(self):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # triggers.rowid,
            # pub_feature.topic as ptopic,
            # triggers.pub_payload,
            # sub_feature.topic as stopic,
            # triggers.sub_payload
            # from triggers
            # join mqtt_feature as sub_feature on sub_feature.mqtt_feature_id = triggers.sub_mqtt_feature_id
            # join mqtt_feature as pub_feature on pub_feature.mqtt_feature_id = triggers.pub_mqtt_feature_id
            # order by sub_feature.topic
        # """)
        # all = cur.fetchall()
        # cur.close()
        # return all

    # def get_device_info(self, rowid):
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # topic,
            # true_value,
            # false_value
        # from mqtt_device
        # join mqtt_feature on mqtt_feature.friendly_name = mqtt_device.friendly_name
        # where
            # mqtt_feature.rowid = ?
        # """, (rowid,))
        # rec = cur.fetchone()
        # cur.close()
        # print("get_device_info returned [%s]" % (rec,))
        # return rec

    # def get_timers_for_today(self):
        # print("get_timers_for_today")
        # cur = self.con.cursor()
        # cur.execute("""
        # select
            # timer_id,
            # mqtt_feature.mqtt_feature_id as mqtt_feature_id,
            # mqtt_feature.topic as topic,
            # mqtt_feature.true_value as true_value,
            # mqtt_feature.false_value as false_value,
            # days,
            # start_type,
            # start_hour,
            # start_minute,
            # start_offset,
            # stop_type,
            # stop_hour,
            # stop_minute,
            # stop_offset,
            # invert,
            # state
            # from timers
            # join mqtt_feature on mqtt_feature.mqtt_feature_id = timers.mqtt_feature_id
            # WHERE days LIKE strftime('%%%w%%','now' ,'localtime')
        # """)
        # all = cur.fetchall()
        # return all
        
    
       
def test_data():
        inserts = """
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('Alarm chime','four chime alarm','manIP');
    
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('home heater','house fau','manIP');
    
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('door','on deck','manIP');
    
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('water leak2','leak detector','manIP');
    
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('door bell button','ringgy thinggy on the wall','manIP');
    
INSERT INTO "mqtt_device" ("friendly_name","description","source") 
    VALUES ('hall light','large light on wall','manIP');

INSERT INTO "mqtt_feature" ("mqtt_feature_id","friendly_name","property",     "description",            "type",       "access",        "topic",                     "true_value", "false_value") 
    VALUES                  (1,            'Alarm chime',  "sensor",       'westminster abby chime',   'binary',     "sub",           'home/Alarm chime/state',    "westminster", NULL);
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id","friendly_name","property",     "description",            "type",       "access",        "topic",                     "true_value", "false_value") 
    VALUES                  (7,            'Alarm chime',  "sensor",       'ding dong chime',   'binary',     "sub",           'home/Alarm chime/state',    "ding_dong", NULL);
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id","friendly_name","property",     "description",            "type",       "access",        "topic",                     "true_value", "false_value") 
    VALUES                  (8,            'Alarm chime',  "sensor",       'ding ding chime',   'binary',     "sub",           'home/Alarm chime/state',    "ding_ding", NULL);
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id", "friendly_name", "property",    "description",  "type",   "access",                      "topic",                  "true_value","false_value") 
    VALUES                 (9,              'home heater',  "controller",   'turn up/down', 'binary',               "sub",                         'home/home heater/state', '1',          '0');

INSERT INTO "mqtt_feature" ("mqtt_feature_id", "friendly_name", "property",    "description",  "type",   "access",                      "topic",                  "true_value","false_value") 
    VALUES                 (3,              'hall light',  "controller",   'turn on/off', 'binary',               "sub",                         'home/hall light/state', 'on',          'off');
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id","friendly_name", "property", "description",       "type",   "access",                     "topic",           "true_value", "false_value") 
    VALUES                 (4,             'door',          'sensor',   'side door sensor',   'binary',              "pub",                       'home/door/state', 'open',       'closed');
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id", "friendly_name", "property", "description", "type",  "access",                            "topic",                    "true_value","false_value") 
    VALUES                 (5,              'water leak2','   sensor',   'Kitchen sink', 'binary',                  "pub",             'home/water leak2/status', 'leaking',   "not");
    
INSERT INTO "mqtt_feature" ("mqtt_feature_id", "friendly_name",     "property", "description",    "type",   "access",                    "topic",                         "true_value",  "false_value") 
    VALUES                 (6,              'door bell button',  'state',    'at front door',   'binary',            "pub",           'home/door bell button/button',  "pressed",  NULL);

INSERT INTO "cameras" ("camera_name","url","user","password","rotate") VALUES ('Driveway','http://192.168.0.4/cgi-bin/snapshot.cgi?channel=1','admin','alert.Away','');
INSERT INTO "cameras" ("camera_name","url","user","password","rotate") VALUES ('Front door','http://192.168.0.3/cgi-bin/snapshot.cgi?channel=4','admin','dr0wssap!','90');
INSERT INTO "cameras" ("camera_name","url","user","password","rotate") VALUES ('Side door','http://192.168.0.3/cgi-bin/snapshot.cgi?channel=4','admin','dr0wssap!','90');

INSERT INTO "emailaddr" ("emailaddr_name","email_address") VALUES ('bill','bill@foo.com');
INSERT INTO "emailaddr" ("emailaddr_name","email_address") VALUES ('don','don@foo.com');
INSERT INTO "emailaddr" ("emailaddr_name","email_address") VALUES ('Jim','jim@dodgen.us');

INSERT INTO "voice_device" ("mqtt_feature_id","voice_name","port","topic","true_value", "handler") 
    VALUES (3, "light down the hall", '55555','home/hall light/state',"1","wemo");
    
INSERT INTO "timers" ("mqtt_feature_id", "days","start_type","start_hour","start_minute","start_offset","stop_type","stop_hour","stop_minute","stop_offset","time_to_stop","time_to_start","seconds_from_midnight","state") 
    VALUES (2,'0,1,2,3,4,5,6','Sunrise',0,0,'0','Sunrise',0,0,'30',NULL,NULL,NULL,NULL);

INSERT INTO "triggers" ("sub_mqtt_feature_id", "sub_payload", "pub_mqtt_feature_id", "pub_payload") 
    VALUES (6, 'pressed', 3, 'on');
INSERT INTO "triggers" ("sub_mqtt_feature_id", "sub_payload", "pub_mqtt_feature_id", "pub_payload") 
    VALUES (6, 'pressed', 8, 'ding ding chime');
INSERT INTO "triggers" ("sub_mqtt_feature_id", "sub_payload", "pub_mqtt_feature_id", "pub_payload") 
    VALUES (4, 'pressed', 3, 'on');

INSERT INTO "events" ("mqtt_feature_id","events_name","matching_payload","subject","body") 
    VALUES (6, 'Door bell pressed','pressed','Someone is at the door','Me thinks a knave has left the hatch open');

-- testset for simple_emailer 
INSERT INTO "cameras_in_events" ("event_id","camera_name") VALUES (1,'Side door');
INSERT INTO "cameras_in_events" ("event_id","camera_name") VALUES (1,'Front door');

INSERT INTO "emailaddr_in_events" ("event_id","emailaddr_name") VALUES (1,'Jim');
INSERT INTO "emailaddr_in_events" ("event_id","emailaddr_name") VALUES (1,'don');

"""
        xprint("loading test data")
        cur = self.con.cursor()
        cleaned_statements = process_sql(inserts)
        for stmt in cleaned_statements:
            try:
                cur.execute(stmt)
            except Exception as e:
                xprint(f"\n{stmt}\n{e}")
                exit()
        

    # def initialize(self, create_test_data=False):
        # cur = self.con.cursor()
        # cleaned_statements = process_sql(database_schema)
        # for stmt in cleaned_statements:
            # #xprint(stmt)
            # try:
                # cur.execute(stmt)
            # except Exception as e:
                # xprint(f"\n{stmt}\n{e}")
                # exit()
                
def process_sql(sql_text):
        # 1. Split into individual lines to strip inline comments safely
        lines_raw = sql_text.split('\n')
        clean_lines = []
        for line in lines_raw:
            # Split by comment marker and take the left side (the actual SQL code)
            code_part = line.split('--')[0]
            # Only keep it if it contains actual characters
            if code_part.strip():
                clean_lines.append(code_part.strip())  
        # 2. Join the cleaned lines back together with a space
        #    This safely flattens internal newlines into a single line
        flattened_sql = " ".join(clean_lines)
        # 3. Now it is safe to split into distinct statements by semicolon
        statements = [stmt.strip() for stmt in flattened_sql.split(';') if stmt.strip()]
        return statements    
                    
async def aio_initialize(db):
        cleaned_statements = process_sql(database_schema)
        for stmt in cleaned_statements:
            #xprint(stmt)
            try:
                await db.execute(stmt)
            except Exception as e:
                xprint(f"\n{stmt}\n{e}")
                exit()
        await db.commit()
        
def initialize(db):
        cleaned_statements = process_sql(database_schema)
        for stmt in cleaned_statements:
            #xprint(stmt)
            try:
                db.execute(stmt)
            except Exception as e:
                xprint(f"\n{stmt}\n{e}")
                exit()
        db.commit()
        
# def insert_or_update_device(db, description, name, source):
        # db.execute("select description from mqtt_device where friendly_name = ?", (name,))
        # row = db.fetchone()
        # # new or reuse of a name, replace would fire cascade delete
        # if row is None or  row["description"] != description:
            # db.execute(
                # """
                # insert or replace into mqtt_device
                    # (description,
                    # friendly_name,
                    # source)
                # values (?,?,?)
                # """,
                    # (description, name, source))
            # new = True
        # else: # exists, timestamp it
            # db.execute("update mqtt_device set date = unixepoch() where friendly_name = ?", (name,))
            # new = False
        # return new  
              
# def insert_device_feature(db, data_list):
    # # data_list should be a list of tuples or dictionaries
        # print("insert_device_feature:")
        # query = """
            # INSERT OR IGNORE INTO mqtt_feature (
                # friendly_name, property, description, type,
                # access, topic, true_value, false_value
            # ) VALUES (
                # :friendly_name, :property, :description, :type,
                # :access, :topic, :true_value, :false_value
            # )
        # """
    # # Use executemany for bulk performance
        # db.execute(query, data_list)
        # if cur.rowcount > 0:
            # print(f"insert_device_feature Success! Inserted row with ID: {cur.lastrowid}")
        # else:
            # print("insert_device_feature Failure: No rows were inserted.")
        # return db.rowcount
                
def load_test_data():
    xprint("opening database")
    db=database(row_factory=True)
    xprint("create tables")
    db.initialize()
    xprint("load test data")
    db.test_data()
    xprint("\ninitialized and test data loaded")
    
# test stuff  not running when imported
if __name__ == "__main__":
    input("You are destroying devices.db")
    input("You are destroying devices.db")
    input("YOU ARE DESTROYING DEVICES.DB")
    load_test_data()
    #all = db.get_all_devices_features()
    #import pprint
    #pprint.pprint(all)
    #pprint.pprint(f"{[dict(row) for row in all]}")
    # print(db.cook_devices_features_for_html())
    # print(db.delete_device(13))
    # rc = db.insert_or_update_device("no addr test", "foobar", "IP")
    # print(rc)

    # rc = database.insert_device_feature(
    #   "foobar",
    #   "state",
    #   "relay1",
    #   "binary",
    #   "sub",
    #   "/home/foobar/thing",
    #   "ON",
    #   "OFF")
    # print(rc)
    # print(db.delete_device(13))

    #db.get_all_manual_devices()
    # print("database  opened")
    #js =db.make_wifi_tail("OFF","ON", "/dodod/set","/dodod/get")
    #print(js)
    #print("initialize?")
    #input()
    #db.initialize(create_test_data=True)
    #print(db.get_all_wemo())
    # db.insert_or_update_device("water")
    # db.create_broker([server1])
    # row = [0,"server", "server.local","", "", "" ]
    # db.update_broker(row)
    # row = [0,"another server", "server.local","", "", "" ]
    # db.update_broker(row)
    # brokers = db.get_all_brokers()
    # print (brokers)

    # """rowid,device_name, topic, payload_on, payload_off,payload_state,
    #       broker_name, client_id """

    # db.insert_or_update_device("a foo device", "foo", "IP")

    # db.insert_or_update_device(row)
    # devices = db.get_all_devices()
    # for row in devices:
    #   print(row)
    #   #for col in row:
    #       #print(col)
    # row = db.get_device(4)

    # if row == None:
    #   print("not found")
    # print(row)
    #d = db.get_fauxmo_devices()
    #print(d)
    
