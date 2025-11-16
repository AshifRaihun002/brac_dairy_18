# -*- coding: utf-8 -*-

def migrate(cr, version):
    # First, update the last_cip_id to NULL where it points to non-existent records
    cr.execute("""
        UPDATE fleet_trip 
        SET last_cip_id = NULL 
        WHERE last_cip_id IS NOT NULL 
        AND last_cip_id NOT IN (SELECT id FROM fleet_vehicle_cip)
    """)
    
    # Then, update the last_cip_id to point to the correct record in fleet_cip
    cr.execute("""
        UPDATE fleet_trip ft
        SET last_cip_id = (
            SELECT fc.id 
            FROM fleet_cip fc 
            WHERE fc.fleet_trip_id = ft.id 
            ORDER BY fc.create_date DESC 
            LIMIT 1
        )
        WHERE last_cip_id IS NULL
    """)
