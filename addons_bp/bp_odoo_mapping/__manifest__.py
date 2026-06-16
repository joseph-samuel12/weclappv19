# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    "name": "Bloopark Odoo Mapping",
    "version": "1.0",
    "category": "Tools",
    "description": "Mapping Odoo fields across external systems.",
    "author": "bloopark systems GmbH & Co. KG",
    "website": "https://www.bloopark.de",
    "depends": ["base"],
    "data": [
        # data
        "data/ir_action_data.xml",
        "data/mapping_security.xml",
        # security
        "security/mapping_security.xml",
        "security/ir.model.access.csv",
        # Views
        "views/menus.xml",
        "views/odoo_mapping_views.xml",
    ],
    "installable": True,
    "auto_install": False,
    "license": "OPL-1",
    "application": True,
    "external_dependencies": {
        "python": [
            "pandas",
        ],
    },
}
