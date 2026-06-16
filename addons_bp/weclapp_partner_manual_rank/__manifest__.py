# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Partner Manual Rank',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Extend Partner Manual Rank OCA with Weclapp',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['weclapp_contacts', 'partner_manual_rank', 'bp_odoo_mapping'],
    'data': [
        'data/mapping_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
