# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models


class WeclappTax(models.Model):
    _name = 'weclapp.account.tax'
    _inherit = ['weclapp.odoo.mixin']
    _description = "Weclapp Tax"

    display_name = fields.Char("Display Name", compute="_compute_display_name")
    name = fields.Char("Name", required=True)
    value = fields.Char("Tax Value")

    @api.depends('name', 'value')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = f"{rec.name} - {rec.value}"

    def name_get(self):
        result = []
        for record in self:
            result.append((record.id, f"{record.name} - {record.value}"))
        return result
