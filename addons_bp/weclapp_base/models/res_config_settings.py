# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _name = "res.config.settings"
    _inherit = ["weclapp.connector.mixin", "res.config.settings"]
    _description = "Configuration settings"

    url = fields.Char(
        related="company_id.weclapp_url",
        readonly=False,
    )
    api_token = fields.Char(
        related="company_id.weclapp_api_token",
        readonly=False,
    )
