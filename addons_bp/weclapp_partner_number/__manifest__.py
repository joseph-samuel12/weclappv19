# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Partner Number',
    'version': '1.0',
    'category': 'Tools',
    'description': """
This addons will let you add customer number and supplier number to Odoo Partners
from Weclapp.
""",
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['weclapp_contacts', 'bp_odoo_mapping'],
    'data': [
        'data/mapping_data.xml',
        'views/res_partner.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
