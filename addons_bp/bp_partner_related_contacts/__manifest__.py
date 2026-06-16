# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    "name": "Partner Related Contacts",
    "version": "1.0",
    "category": "Contacts",
    "description": """Link Contacts to Persons and Companies.
This module will allow you to link contacts to persons and companies in a
different way than parents and children, when one contact can be related to
one and only one person or company.

With this module you can link contacts to persons and companies in a many2many
relationship, allowing you to link a contact to multiple persons and companies.
""",
    "author": "bloopark systems GmbH & Co. KG",
    "website": "https://www.bloopark.de",
    "depends": ["contacts"],
    "data": [
        "security/ir.model.access.csv",
        "views/res_partner.xml",
        "wizard/select_parent_wizard.xml",
    ],
    "installable": True,
    "auto_install": False,
    "license": "OPL-1",
    "application": True,
}
