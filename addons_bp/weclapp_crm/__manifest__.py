# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp CRM',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Extend CRM with Weclapp',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': ['crm', 'weclapp_base', 'weclapp_account'],
    'data': [
        'data/mapping_data.xml',
        'data/resource_data.xml',
        'views/crm_stage_views.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': True,
}
