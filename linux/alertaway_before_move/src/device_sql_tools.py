def insert_or_update_device(db, description, name, source):
        try:
            cursor = db.execute("select description from mqtt_device where friendly_name = ?", (name,))
            row = cursor.fetchone()
        except Exception as e:
            print(f"[load_IP_device_data] insert_or_update_device failed: {e}")
            traceback.print_exc()
        # new or reuse of a name, replace would fire cascade delete
        if row is None or  row["description"] != description:
            db.execute(
                """
                insert or replace into mqtt_device
                    (description,
                    friendly_name,
                    source)
                values (?,?,?)
                """,
                    (description, name, source))
            new = True
        else: # exists, timestamp it
            db.execute("update mqtt_device set date = unixepoch() where friendly_name = ?", (name,))
            new = False
        return new  
              
def insert_device_feature(db, data_list):
    # data_list should be a list of tuples or dictionaries
        print("insert_device_feature:")
        query = """
            INSERT OR IGNORE INTO mqtt_feature (
                friendly_name, property, description, type,
                access, topic, true_value, false_value
            ) VALUES (
                :friendly_name, :property, :description, :type,
                :access, :topic, :true_value, :false_value
            )
        """
    # Use executemany for bulk performance
        cursor = db.execute(query, data_list)
        if cursor.rowcount > 0:
            print(f"insert_device_feature Success! Inserted row with ID: {cursor.lastrowid}")
        else:
            print("insert_device_feature Failure: No rows were inserted.")
        return cursor.rowcount
