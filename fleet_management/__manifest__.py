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
    'version': '18.0.1.0.2',
    'license': 'LGPL-3',
    'depends': ['base', 'fleet', 'hr', 'account', 'maintenance','organizational_structure', 'employee_iou'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_sequence.xml',
        'views/fleet_vehicle_views.xml',
        'views/fleet_driver_views.xml',
        'views/fleet_route_views.xml',
        'views/fleet_iou_views.xml',
        'report/driver_detailed_report_menu_view.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}