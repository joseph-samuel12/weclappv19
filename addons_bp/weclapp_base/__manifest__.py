# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

{
    "name": "Weclapp Base",
    "version": "1.0",
    "images": ["static/description/weclapp-cover.png"],
    "category": "Tools",
    "description": "Synchronize data between Odoo and Weclapp ERP",
    "author": "bloopark systems GmbH & Co. KG",
    "website": "https://www.bloopark.de/module/weclapp-stecker",
    "depends": ["base_setup", "mail", "bp_odoo_mapping"],
    "data": [
        # data
        "data/ir_action_data.xml",
        "data/weclapp_security.xml",
        # security
        "security/weclapp_security.xml",
        "security/ir.model.access.csv",
        # views
        "views/menus.xml",
        "views/odoo_mapping_views.xml",
        "views/res_config_settings_views.xml",
        "views/weclapp_resource_views.xml",
    ],
    "installable": True,
    "auto_install": False,
    "license": "OPL-1",
    "application": True,
}
