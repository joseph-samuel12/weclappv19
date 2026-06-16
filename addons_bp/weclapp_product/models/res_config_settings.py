# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    weclapp_pricelist_id = fields.Many2one(
        related="company_id.weclapp_pricelist_id", readonly=False
    )
