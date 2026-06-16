# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp UOM',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Creates UOM',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['uom', 'weclapp_base', 'bp_odoo_mapping'],
    'data': [
        'views/uom_uom_views.xml',
        'data/mapping_data.xml',
        'data/resource_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
