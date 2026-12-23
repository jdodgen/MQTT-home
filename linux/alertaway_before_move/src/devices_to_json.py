import json
# import const
import http_common as config

def devices_to_json():
    devices_dict = {}
    features_dictionary = {}
    with config.db_connect_sync() as db:
        cursor = db.execute("""
            select  distinct
                friendly_name,
                description,
                source,
                date
            from mqtt_device
            """)
        devices = cursor.fetchall()
        for dev in devices:
            (friendly_name, description, source,date) = dev
            devices_dict[friendly_name] = {
                "description": description,
                "source": source,
                "date": date,
                }
        cursor = db.execute("""
        select
            friendly_name,
            property,
            description,
            type,
            access,
            topic,
            true_value,
            false_value
        from mqtt_feature
        order by friendly_name, property
        """)
        features = cursor.fetchall()
        current_friendly_name = None
        for feat in features:
            (friendly_name, 
                property,  
                description, 
                type,
                access, 
                topic,
                true_value,  
                false_value,
                ) = feat
            #print(feat)
            if current_friendly_name == None:
                current_friendly_name = friendly_name       
            if current_friendly_name == friendly_name:
                features_dictionary[property] = {
                    "description": description,
                    "type": type,
                    "access": access,
                    "topic": topic,
                    "true_value": true_value,
                    "false_value": false_value,
                    }
            else:
                devices_dict[current_friendly_name]["features"] = features_dictionary
                #print(json.dumps( devices_dict, sort_keys=True, indent=4) )
                features_dictionary = {}
            current_friendly_name = friendly_name
            # print(feat)
    devices_dict[current_friendly_name]["features"] = features_dictionary
    as_json = json.dumps( devices_dict, sort_keys=True, indent=4) 
    #foo = json.loads(as_json) 
    #print(foo)
    return as_json

if __name__ == "__main__":
    js = devices_to_json()
    print(js)
    f = open("mqtt_json.js", "w")
    f.write(js)
    f.close()
