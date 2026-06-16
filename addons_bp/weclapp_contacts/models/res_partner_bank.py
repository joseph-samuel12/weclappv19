# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import fields, models


class ResPartnerBank(models.Model):
    _name = 'res.partner.bank'
    _inherit = ['res.partner.bank', 'weclapp.odoo.mixin']

    external_bank_name = fields.Char()
    external_bank_bic = fields.Char()
    external_bank_name_missing = fields.Boolean(
        help="Technical field to specify that the bank name is empty. "
        "As this data is coming from Contact's bank account, not always the "
        "creditInstitute is set."
    )
