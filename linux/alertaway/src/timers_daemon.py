# MIT licence, copyright 2025,2026 Jim Dodgen
VERSION = 0.4
TESTING_NO_BROKER = True

import time
import suntime
import datetime
from dateutil import tz
import asyncio
#from datetime import datetime, time, timezone
from aiomqtt import Client
# import multiprocessing
# import message
import http_common as config
import timers_tools

LOCAL_TZ = datetime.datetime.now().astimezone().tzinfo
ONE_HOUR_IN_SECONDS = 3600

def time_now():
    now_local = datetime.datetime.now().astimezone()
    return now_local.strftime('%H:%M:%S')
    
def seconds_to_hours_str(total_seconds):
    hours, remainder = divmod(int(total_seconds), 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes}"
    
print(f"current time at start {time_now()}")

xprint = print 
my_name = "[timers_daemon]"
def print(*args, **kwargs): 
    # return
    xprint(my_name, *args, **kwargs) 


async def sleep_until_one_second_after_midnight():
    now = datetime.datetime.now()
    target = now.replace(hour=0, minute=1, second=0, microsecond=0)
    if now >= target:
        target += datetime.timedelta(days=1)
    wait_seconds = (target - now).total_seconds()
    print(f"[sleep_until_one_second_after_midnight]Current time: {time_now()}")
    print(f"[sleep_until_one_second_after_midnight]Sleeping ({seconds_to_hours_str(wait_seconds)} hours) until: {target.strftime('%Y-%m-%d %H:%M:%S')}\n")
    await asyncio.sleep(wait_seconds)
    print(f"[sleep_until_one_second_after_midnight]Waking up! It is now {time_now()}")

def seconds_to_event(event_time):
    local_time = time.localtime()
    local_time_seconds_since_midnight = local_time.tm_hour * ONE_HOUR_IN_SECONDS + local_time.tm_min * 60 + local_time.tm_sec
    seconds = event_time - local_time_seconds_since_midnight
    return event_time #seconds
    
def calc_seconds(sunrize_seconds, sunset_seconds, lat_long, time_type, hour, minute, offset):
    print(f"calc_seconds: '{time_type}' {hour}:{minute} or {offset}")
    match time_type:
        case "Sunset":
            print(f"sunset at this hour {seconds_to_hours_str(sunset_seconds)}")
            seconds = seconds_to_event(sunset_seconds + (int(offset) * 60))
        case "Sunrise":
            print(f"sunrise at this hour {seconds_to_hours_str(sunrize_seconds)}")
            seconds = seconds_to_event(sunrize_seconds + (int(offset) * 60))
        case _: 
            since_midnight = (int(minute) * 60) + (int(hour) * ONE_HOUR_IN_SECONDS) 
            print(f"hours since_midnight [{seconds_to_hours_str(since_midnight)}]")
            seconds = seconds_to_event(since_midnight)
    print(f"calc_seconds: time until event [{seconds_to_hours_str(seconds)}]")
    return seconds

def midnight_seconds_to_utc(seconds_from_midnight: int) -> datetime.datetime:
    """Converts today's wall-clock seconds since midnight into an exact UTC datetime."""
    now_local = datetime.datetime.now(LOCAL_TZ)

    clamped = max(0, min(86399, int(seconds_from_midnight)))
    hours, rem = divmod(clamped, ONE_HOUR_IN_SECONDS)
    minutes, seconds = divmod(rem, 60)

    local_target = datetime.datetime.combine(
        now_local.date(),
        datetime.time(hours, minutes, seconds),
        tzinfo=LOCAL_TZ,
    ).replace(fold=0)
    return local_target.astimezone(datetime.timezone.utc)


# async def wait_and_send(target_seconds: int, topic: str, payload, cfg: dict):
  # target_utc = midnight_seconds_to_utc(target_seconds)
  # delay = (target_utc - datetime.datetime.now(timezone.utc)).total_seconds()

  # # If the target wall-clock time already passed today (e.g., process restarted mid-day), exit or handle immediately
  # if delay <= 0:
    # return

  #await asyncio.sleep(delay)
  # ... your existing MQTT publish logic using topic, payload, cfg ...

async def wait_and_send(target_seconds, topic, payload, cfg):
    try:
        print(f"wait_and_send: task starting: {time_now()}: [{topic}][{payload}]")
        print(f"wait_and_send: task starting: target_seconds since midnight: {target_seconds:.0f} time {seconds_to_hours_str(target_seconds)}")
        target_utc = midnight_seconds_to_utc(target_seconds)
        seconds = (target_utc - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        print(f"wait_and_send: adjusted seconds [{topic}][{payload} wait time {seconds_to_hours_str(seconds)}]")
        if seconds <= 0:
            print(f"wait_and_send: late_startup, not sleeping, exiting [{topic}][{payload}]")
        else:
            print(f"wait_and_send: async task sleeping [{topic}][{payload}]")
            try:
                await asyncio.sleep(seconds) 
                local = datetime.datetime.now().astimezone()
                print(f"wait_and_send:  waking: time now[{time_now()}] scheduled [{seconds_to_hours_str(target_seconds)}] [{topic}][{payload}]")
               
            except asyncio.CancelledError:
                print(f"wait_and_send: Task for [{topic}] cancelled because day changed.")
                raise
            if TESTING_NO_BROKER:
                return
            max_attempts = 6
            for attempt in range(1, max_attempts + 1):
                try:
                    async with Client(hostname=cfg["local_broker_ip"], port=cfg["local_broker_port"]) as client:
                        await client.publish(topic, payload)
                        await asyncio.sleep(3)
                        await client.publish(topic, payload)
                        await asyncio.sleep(3)
                        await client.publish(topic, payload)
                    break
                except Exception as e:
                    print(f"wait_and_send {time_now()}: Failed to send to {topic}: {e}")
                    if attempt < max_attempts:
                        try:
                            await asyncio.sleep(10 * attempt)
                        except asyncio.CancelledError:
                            raise   
    except Exception as e:
            print(f"wait_and_send failed {e}")

async def process_timer(sunrize_seconds, sunset_seconds, lat_long, atime, current_day_tasks, cfg):
    topic =         atime["topic"]
    true_value =    atime["true_value"]
    false_value =   atime["false_value"]
    start_type =    atime["start_type"]
    start_hour =    atime["start_hour"]
    start_minute =  atime["start_minute"]
    start_offset =  atime["start_offset"]
    stop_type =     atime["stop_type"]
    stop_hour =     atime["stop_hour"]
    stop_minute =   atime["stop_minute"]
    stop_offset =   atime["stop_offset"]
    invert =        atime["invert"] 
    
    start_value = false_value if invert else true_value
    stop_value =  true_value  if invert else false_value
    
    start_seconds = calc_seconds(sunrize_seconds, sunset_seconds, lat_long, start_type, start_hour, start_minute, start_offset)
    stop_seconds = calc_seconds(sunrize_seconds, sunset_seconds, lat_long, stop_type,  stop_hour,  stop_minute,  stop_offset)
    print(f"process_timer: start {start_seconds:.1f} stop {stop_seconds:.1f}")
    #if stop_seconds > start_seconds: # DST some times causes stop time to have passed after sunrise/or sunset
    t1 = asyncio.create_task(wait_and_send(start_seconds, topic, start_value, cfg))
    t2 = asyncio.create_task(wait_and_send(stop_seconds,  topic, stop_value, cfg))
    current_day_tasks.extend([t1, t2])
    await asyncio.sleep(2)

async def start_timers(lat_long, times, current_day_tasks):
    cfg = config.get_db_config()
    timetools = timers_tools.tools()
    (sunrize_seconds, sunset_seconds) = timetools.get_sunset_sunrise_since_midnight()
    for atime in times:
        print("start_timers starting:", atime["topic"])
        await process_timer(sunrize_seconds, sunset_seconds, lat_long, atime, current_day_tasks, cfg)

async def main():
    import database
    db = database.database(row_factory=True)
    
    # Container to hold current day's active scheduled sleep tasks
    current_day_tasks = []
    
    # Initial startup for day one
    await start_timers(config.get_db_config()["lat_long"], db.get_timers_for_today(), current_day_tasks)
    while True:
        await sleep_until_one_second_after_midnight()
        print(f"{time_now()} Midnight reached. Purging yesterday's lingering scheduled tasks...")
        for task in current_day_tasks:
            if not task.done():
                task.cancel()
        current_day_tasks.clear()
        timers_for_today = db.get_timers_for_today()
        # Load up fresh configs and spin up new clean tasks
        await start_timers(config.get_db_config()["lat_long"], timers_for_today, current_day_tasks)
        # this is a hack to handle the time  change for DST if needed 2 hours after midnight
        # await asyncio.sleep(TWO_HOURS_IN_SECONDS)
        # for task in current_day_tasks:
            # if not task.done():
                # task.cancel()
        # current_day_tasks.clear()
        # await start_timers(config.get_db_config()["lat_long"], timers_for_today, current_day_tasks)


if __name__ == "__main__":
    asyncio.run(main())
