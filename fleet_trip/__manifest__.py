# -*- coding: utf-8 -*-
{
    'name': "BDFP Fleet Management",
    'summary': "Custom Fleet Management for BRAC Dairy & Food Products",
    'description': """
        Implements the end-to-end fleet management process including:
        - Master Data (Vehicles, Drivers, Routes)
        - Transport Requisitions from Chilling Centers
        - Dynamic Trip Allocation
        - Gate In/Out and Trip Monitoring
        - Incident Management
        - Workshop & Maintenance Requisitions
        - IOU & Expense Management
    """,
    'author': "MISL",
    'website': "https://mirinfosys.ergov.com/",
    'category': 'Operations/Fleet',
    'version': '18.0.1.0.0',
    'depends': ['base', 'fleet', 'hr', 'account', 'maintenance'],
    'data': [
        'security/ir.model.access.csv',
        'views/fleet_vehicle_views.xml',
        'views/fleet_driver_views.xml',
        'views/fleet_route_views.xml',
        'views/transport_requisition_views.xml',
        'views/fleet_trip_views.xml',
        'views/fleet_incident_views.xml',
        'views/workshop_requisition_views.xml',
        'views/fleet_menus.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}