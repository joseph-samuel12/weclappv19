# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Product',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Creates Odoo Products from Weclapp Products',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': [
        'product',
        'weclapp_base',
        'weclapp_contacts',
        'weclapp_uom',
        'stock',
        'bp_odoo_mapping',
    ],
    'data': [
        'data/categories_mapping.xml',
        'data/products_mapping.xml',
        'data/pricelist_items_mapping.xml',
        'data/resource_data.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
