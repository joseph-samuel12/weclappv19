# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Account',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Creates account moves',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': [
        'base',
        'account',
        'account_invoice_extract',
        'weclapp_documents',
        'weclapp_base',
        'bp_odoo_mapping',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/mapping_data.xml',
        'data/resource_data.xml',
        'views/account_tax_views.xml',
        'views/weclapp_account_tax_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
