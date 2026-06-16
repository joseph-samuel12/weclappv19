# Part of bloopark systems.
# See LICENSE file for full copyright and licensing details.

from odoo import models


class HelpdeskTeam(models.Model):
    _name = 'helpdesk.team'
    _inherit = ['helpdesk.team', 'weclapp.odoo.mixin']
