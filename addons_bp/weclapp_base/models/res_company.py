# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    weclapp_url = fields.Char(string="URL")
    weclapp_api_token = fields.Char(string="API Token")
