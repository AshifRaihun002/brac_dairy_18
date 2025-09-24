{
    'name': 'Purchase Order Discount',
    'version': '18.0.1.0.0',
    'category': 'Purchases',
    'summary': 'Add discount functionality to purchase orders',
    'description': """
        This module allows users to apply discounts on purchase orders 
        either as fixed amount or percentage, with automatic distribution 
        to order lines.
    """,
    'author': 'MISL',
    'website': 'https://www.yourcompany.com',
    'depends': ['purchase'],
    'data': [
        'views/purchase_order_discount.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}