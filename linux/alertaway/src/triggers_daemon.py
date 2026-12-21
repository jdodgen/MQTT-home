# MIT License Copyright 2026 Jim Dodgen

import asyncio
from aiomqtt import Client
#import database
import http_common as config

xprint = print 
my_name = "[triggers_daemon]"
def print(*args, **kwargs): 
    xprint(my_name, *args, **kwargs) 
    
def clean_msg(raw):
    # Handle both bytes and str safely
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    return (
        raw.replace("{", "")
        .replace("}", "")
        .replace('"', "")
        .replace(" ", "")
        .lower()
    )
    
class AsyncTriggersDaemon:
    def __init__(self):
        self.triggers = {}
        self.db = None      # Replace with your async DB client
        self.client = None  # Replace with your async MQTT client
        
    @classmethod
    async def create(cls):
        self = cls()
        await self.load_triggers()
        return self

    async def load_triggers(self):
        #db = database.database(row_factory=True)
        async with config.db_connect() as db:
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
                raw_triggers = await cursor.fetchall()
        #raw_triggers = db.get_all_triggers()
        #db.close()
        self.triggers.clear()
        for t in raw_triggers:
            pub_topic = t["ptopic"]
            pub_payload = t["pub_payload"].encode()
            sub_topic = t["stopic"]
            sub_payload = t["sub_payload"].encode()
            if sub_topic not in self.triggers:
                self.triggers[sub_topic] = {}
            if sub_payload not in self.triggers[sub_topic]:
                self.triggers[sub_topic][sub_payload] = []  
            self.triggers[sub_topic][sub_payload].append([pub_topic, pub_payload])
        print(f"Trigger structure updated: {self.triggers}")

    async def handle_message(self, client, topic: str, payload: bytes):
        if topic not in self.triggers:
            print(f"topic not found: {topic}")
            return
        one_or_more_found = False
        print(f"working topic: {topic} payload {payload}")
        for trigger_payload in self.triggers[topic]:  # loop though target
            print(f"trigger_payload {trigger_payload}")
            if clean_msg(trigger_payload) in clean_msg(payload):  # some payloads contain lots of other things
                one_or_more_found = True
                print(f"Processing topic: {topic} with payload: {payload}")
                things_to_pub = self.triggers[topic][trigger_payload]
                for target_topic, target_payload in things_to_pub:
                    print(f"publishing [{target_topic}], [{target_payload}]")
                    await client.publish(target_topic, target_payload)
        if one_or_more_found:
            print(f"Unknown payload for topic {topic}: {payload}")

    async def mqtt_loop(self):
        reconnect_delay = 1  # Start with a 1-second delay on disconnect
        #cfg = config.get_db_config()
        while True:
            try:
                async with Client(hostname=config.MQTT_LOCAL_IP, port=int(config.MQTT_LOCAL_PORT)) as client:
                    print("broker connected")
            except Exception as e:
                print(f"failed to connect to broker {e}")
                await asyncio.sleep(5)  # Safe delay before trying to boot up again
            else:
                for sub_topic in self.triggers:
                    print(f"subscribing to: {sub_topic}")
                    await client.subscribe(sub_topic)
                async for message in client.messages:
                    try:
                        # Inner try/except: A bad message shouldn't drop the connection
                        await self.handle_message(client, message.topic.value, message.payload)
                    except Exception as msg_err:
                        print(f"Error processing message on {message.topic}: {msg_err}")

async def main():
    daemon = await AsyncTriggersDaemon.create()
    await daemon.mqtt_loop()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Daemon stopped safely.")
