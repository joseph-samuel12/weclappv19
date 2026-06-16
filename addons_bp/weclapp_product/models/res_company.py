# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    weclapp_pricelist_id = fields.Many2one(
        "product.pricelist", "Default Wecalpp Pricelist"
    )
