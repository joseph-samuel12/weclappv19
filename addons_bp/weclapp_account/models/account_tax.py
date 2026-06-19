# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class AccountTax(models.Model):
    _inherit = 'account.tax'

    weclapp_tax_id = fields.Many2one("weclapp.account.tax", "Related Weclapp Tax")
    external_id = fields.Integer(related="weclapp_tax_id.external_id", store=True)
