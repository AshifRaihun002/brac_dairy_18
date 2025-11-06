# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """
    Migration script to fix invalid last_cip_id references in fleet_vehicle table.
    """
    # First, check if the column exists to avoid errors
    cr.execute("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name='fleet_vehicle' AND column_name='last_cip_id'
    """)
    
    if not cr.fetchone():
        _logger.info("last_cip_id column does not exist in fleet_vehicle table")
        return
        
    # Get the count of invalid references before fixing
    cr.execute("""
        SELECT COUNT(*) 
        FROM fleet_vehicle 
        WHERE last_cip_id IS NOT NULL 
        AND last_cip_id NOT IN (SELECT id FROM fleet_vehicle_cip)
    """)
    invalid_count = cr.fetchone()[0]
    
    if invalid_count > 0:
        _logger.info("Found %s invalid last_cip_id references to fix", invalid_count)
        
        # Fix any invalid references by setting them to NULL
        cr.execute("""
            UPDATE fleet_vehicle 
            SET last_cip_id = NULL 
            WHERE last_cip_id IS NOT NULL 
            AND last_cip_id NOT IN (SELECT id FROM fleet_vehicle_cip)
        """)
        
        _logger.info("Successfully fixed %s invalid last_cip_id references", invalid_count)
    else:
        _logger.info("No invalid last_cip_id references found")
