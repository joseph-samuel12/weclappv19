# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Helpdesk',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Extend Helpdesk with Weclapp',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['helpdesk', 'weclapp_documents', 'weclapp_base', 'weclapp_mail'],
    'data': [
        'data/mapping_data.xml',
        'data/resource_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
