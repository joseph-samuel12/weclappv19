# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Purchases',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Extend Purchases with Weclapp',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['purchase', 'weclapp_documents', 'weclapp_base', 'weclapp_account'],
    'data': [
        'data/mapping_data.xml',
        'data/product_data.xml',
        'data/resource_data.xml',
        'data/account_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
