# fauxmo_manager.py
'''
MIT License

Copyright (c) 2023,2024 Jim Dodgen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
'''
import os
#import subprocess
import time
# import fauxmo.cli
# print("cli path", fauxmo.cli.__file__)
# import const
# import database
# import multiprocessing
#from message import our_ip_address
import http_common as config

# sudo iptables -t nat -A PREROUTING -p tcp --dport 80 -j REDIRECT --to-ports 52000-52600
cfg = config.get_db_config()
#print(cfg)
BROKER_IP   = config.MQTT_LOCAL_IP
BROKER_PORT = config.MQTT_LOCAL_PORT
cfg = None
#
# conditional print
my_name = "fauxmo_manager"
xprint = print # copy print
def print(*args, **kwargs): # replace print
    #return
    xprint("["+my_name+"]", *args, **kwargs) # the copied real print
def print_always(*args, **kwargs): # replace print
    xprint("["+my_name+"]", *args, **kwargs) # the copied real print
#
#
# because this json is simple and 
# because I want it to be easy to read
# formatted it like this making it less work for the http server to display
#

head = """
{
    "FAUXMO": {
        "ip_address": "auto"
    },
    "PLUGINS": {
        "MQTTPlugin": {
            "path": "%s",
            "DEVICES": ["""

tail = """
            ]
        }
    }
}
"""
per_device_minimum = """
                {
                    "port": %s,
                    "name": "%s",
                    "on_cmd": [ "%s", "%s" ],
                    "off_cmd": [ "%s", "%s" ],
                    "mqtt_server": "%s",
                    "mqtt_port": %s,"""

state_cmd = """
                    "state_cmd": "%s","""
qos_cmd = """
                    "qos": "%s","""
retain_cmd = """
                    "retain": "%s","""
use_fake_state = """
                    "use_fake_state": true,"""
initial_state = """
                    "initial_state": "off","""
client_id ="""
                    "mqtt_client_id": "%s","""

login = """
                    "mqtt_user": "%s",
                    "mqtt_pw": "%s","""

end = """
                },"""


def build_cfg() -> str:
    with config.db_connect_sync() as db:
        cursor = db.execute("""
            select
                port,
                voice_name,
                mqtt_feature.topic,
                mqtt_feature.true_value,
                mqtt_feature.false_value,
                qos,
                retain
            from voice_device
            join mqtt_feature on mqtt_feature.mqtt_feature_id = voice_device.mqtt_feature_id
            where voice_device.handler = "wemo"
            """)
        devices = cursor.fetchall()
    if len(devices) > 0:
        fauxmo_cfg = head % (config.MQTTPLUGIN)
        print("number of fauxmo devices[%s]" % (len(devices),))
        for dev in devices:
            print(f"dev[{dev}]")
            port = dev[0].replace('"','\\"') if type(dev[0]) == str else dev[0]
            name = dev[1].replace('"','\\"')
            topic = dev[2].replace('"','\\"')
            on_payload = dev[3].replace('"','\\"')
            try:
                off_payload = dev[4].replace('"','\\"')
            except:
                off_payload = None
            fauxmo_cfg = fauxmo_cfg + per_device_minimum % (port, name, topic,on_payload, topic, off_payload, BROKER_IP, BROKER_PORT)
            fauxmo_cfg = fauxmo_cfg + use_fake_state  
            fauxmo_cfg = fauxmo_cfg + initial_state
            """
            # in the future this MAY be added to fauxmo mqtt addon
            if dev[8] != "None" and dev[8] != "":
                fauxmo_cfg = fauxmo_cfg +   state_cmd % (dev[8],)
            if dev[9] != "None" and dev[9] != "":
                fauxmo_cfg = fauxmo_cfg +   client_id % (dev[9],)
            if dev[10] != "None" and dev[10] != "":
                fauxmo_cfg = fauxmo_cfg +   login % (dev[10],dev[11])
            if dev[12] != "None" and dev[12] != "":
                fauxmo_cfg = fauxmo_cfg +   qos_cmd % (dev[12],)
            if dev[13] != "None" and dev[13] != "":
                fauxmo_cfg = fauxmo_cfg +   retain_cmd % (dev[13],) """
            fauxmo_cfg = fauxmo_cfg[:-1] + end
        fauxmo_cfg = fauxmo_cfg[:-1] + tail
        print(fauxmo_cfg)
        return fauxmo_cfg
    else:
        return None
    
# def start_fauxmo_task():
    # print_always("creating process")
    # p = multiprocessing.Process(target=task)
    # p.start()
    # print_always("is_alive =",p.is_alive())
    # return p

# def stop_fauxmo_task(p):
    # print_always("terminating")
    # p.terminate()
    # time.sleep(1)
    # while p.is_alive():
        # print_always("fauxmo wont die")
        # time.sleep(0.1)
    # p.join()
    # p.close()

def task():
    print_always("task starting")
    while True:
        if get_fauxmo_cfg() != None:
            try:
                # process = subprocess.Popen([
                        # "/usr/local/bin/fauxmo", 
                        # "-c", config.FAUXMO_CONFIG_FILE_PATH, 
                        # "-vv"
                        # ])
                os.execl("/usr/local/bin/fauxmo", "-c " + config.FAUXMO_CONFIG_FILE_PATH, "-vv")
                # for testing  /usr/local/bin/fauxmo -c /etc/fauxmo/config.json   "
            except Exception as e:
                print(f"ERROR: /usr/local/bin/fauxmo failed [{e}]")
                pass
            # only returns if it fails
            else:
                print("ERROR: faxmo exited, waiting and restarting")
        else:
            pass
            print("No fauxmo devices")
        time.sleep(config.FAUXMO_SLEEP_SECONDS)  

def get_fauxmo_cfg() -> str:
    fauxmo_cfg = build_cfg()
    if fauxmo_cfg != None:
        # write the config file
        try:
            os.mkdir(config.FAUXMO_DEFAULT_DIR)
        except:
            pass
        fauxmo_config = open(config.FAUXMO_CONFIG_FILE_PATH, "w")
        n = fauxmo_config.write(fauxmo_cfg)
        fauxmo_config.close() 
        
    return fauxmo_cfg

if __name__ == "__main__":
    task()
