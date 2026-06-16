# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    'name': 'Weclapp Contacts',
    'version': '1.0',
    'category': 'Tools',
    'description': 'Extend Contacts with Weclapp',
    'author': 'bloopark systems GmbH & Co. KG',
    'website': 'https://www.bloopark.de',
    'depends': [
        'base',
        'contacts',
        'account',
        'bp_partner_related_contacts',
        'weclapp_base',
    ],
    'data': [
        'data/users_mapping.xml',
        'data/address_mapping.xml',
        'data/bank_accounts_mapping.xml',
        'data/language_mapping.xml',
        'data/contacts_mapping.xml',
        'data/resource_data.xml',
    ],
    'installable': True,
    'auto_install': False,
    'license': "OPL-1",
    'application': False,
}
